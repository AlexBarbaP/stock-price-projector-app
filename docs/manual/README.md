# User manual

The manual describes the app for its owner, page by page, in plain language. Each spec that changes what the owner sees or does updates the matching manual page; the done check (spec 00b) compares user-facing changes against [code-area-map.md](code-area-map.md).

## Pages

- [Build workflow](build-workflow.md): `/spec`, `/plan`, `/build`, `/milestone`, `/status`, approving, answering hard stops, when to push.
- [Register your account](register-account.md): first-time registration, the password rule, why registration closes.
- [Log in and log out](log-in-and-out.md): the Login screen, the 30-minute idle expiry, logging out.
- [Change your password](change-password.md): Settings, Account, the confirmation field, why other browsers are signed out.
- [App shell, Dashboard and Settings](app-shell.md): the menu, coming-soon screens, logging out, the five Dashboard tiles and first-run card, Settings sections.
- [The daily chain](daily-chain.md): what runs after each daily price update, catch-up, reruns, failures and the `chain_step` log line.
- [Notifications](notifications.md): the list, kinds, unread dot, repeat count, All/Unread filter, Mark as read, Mark all as read, Load more, Open links, empty states.
- [Symbols](symbols.md): adding an EUR listing, why a non-EUR or duplicate listing is refused, latest price and quote refresh, removing a symbol (API only for now).
- [Symbol screen](symbol-screen.md): the header and delayed quote, the data-age badge, stale data, the backfilling state, the price chart with zoom, 1Y/5Y/Max and "Show as table".
- [Wallet: transactions](wallet-transactions.md): recording a buy, sell, dividend or fee, EUR only, rounding, the tracked-Symbol rule, why a sell beyond your holding is refused, the 409 on a race (API only for now).
- [Import screen](import.md): the five steps (Upload, Preview, Match, Duplicates, Confirm), unreadable and ignored rows, matching products to Symbols, "Check again", refusals at confirm, Cancel and "Start again".
- [Import session](import-session.md): uploading a broker CSV, the 5 MB limit, format detection, preview, cancel, the 24-hour expiry and the problems you can get, and "On the Symbol page": sell window, analysis period, gauge and label, limit price, comparison table, projection chart.
- [Wallet](wallet.md): the Wallet screen, quotes refreshed on open, the header, the holdings table (sorting, gain and loss colours, totals row), "Prices as of", missing prices and "—", the Transactions card (filters, Load more, delete dialog), the add and edit sheet, the empty and loading states.
- [Performance series](performance.md): `GET /api/v1/performance`, one Portfolio value and Net invested point per day, how a day is priced, missing prices, the empty difference % (API only for now; the chart arrives with ticket 06-02).
- [Holdings](holdings.md): per-Symbol shares, cost, current value, unrealized and realized gain, dividends, fees paid, totals, the `incomplete` flag, why the list is not paginated (API only for now).
- [Valuation](valuation.md): the projection and suggested-period endpoints, the four models, the Consensus and Target source, data age, the `currency` field, the problems you can get, the settings endpoints (optional `settings_version`, 409 when stale), and "On the Symbol page": sell window, analysis period, gauge and label, limit price, comparison table, projection chart.
- [Withdrawal](withdrawal.md): the Yearly target per calendar year, the dividends option, the previous year's target, and the multipliers by portfolio label (API only for now).
- [Market data settings](market-data-settings.md): the minimum quote interval and the daily job time (API only for now).
- [Preparing broker samples](preparing-broker-samples.md): running the anonymiser on real DEGIRO and IBKR exports, its rules and refusals, extending its column maps, the check by eye, where the samples go.
- [Probing ISIN coverage](probing-isin-coverage.md): developer note on running the ISIN probe against Yahoo with your own list.
- [Re-recording Yahoo cassettes](re-recording-cassettes.md): developer note on the record command, redaction and re-pinning expected values.
- [Browser journeys](e2e-journeys.md): what `make gate` checks in the browser, journey 1 (access), how session expiry is simulated.
- [When something fails unexpectedly](unexpected-errors.md): the error with a reference, the "Unexpected error" notification, repeats.

Each page is `docs/manual/<topic>.md`, listed here when created.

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
  - It includes the P1 timing test for valuation: Period Max, a 5-year sell window, all four models, 10,000 Monte Carlo paths on a seeded 30-year price series, and it must finish in under 1 second. It takes the best of 3 runs, and runs up to 4 more only while still over budget. A failure names the slowest model. The duration is printed in a "timings" section of the backend test log (`.gate/logs/backend-tests.log`). A second timing test projects with the most paths the settings allow (50,000) and must also finish in under 1 second. The settings reject more than 50,000 paths; the published `simulate_gbm` keeps its own 100,000 limit.
- `make gate` is the full check before a milestone: it also starts a separate throwaway copy of the app, drives it in a browser, and writes `gate-report.md` (timings, coverage, browser result). The browser part includes journey 2 (valuation). It does not touch your real stack or data.

## Task worktrees

When agents build several tasks at once, each task gets its own copy of the repository and its own app stack, so they never share a database or ports.

- `make task-up TASK=<spec-id>-<NN>-<slug> SLOT=<1|2|3>` creates `.worktrees/<spec-id>-<NN>/` on a new branch `task/<TASK>` from `main`, with its own `.env`: the Compose project and database volume are named after the task, and every port is the default plus 100 × slot (slot 1: database 5532, API 8100, web 8180). Nothing is started; run `make up` inside the worktree when the running app is needed. Your own checkout is slot 0 and keeps the default ports.
- `make task-down TASK=<spec-id>-<NN>` stops that task's stack if it runs, deletes its database volume, the worktree and its slot. It refuses if the worktree has uncommitted changes or the task is parked in `.backlog/parked/` (add `FORCE=1` to override). The branch is kept: agents never delete branches, so you prune landed ones yourself (see below).
- `make task-list` shows which task holds which slot; `make task-clean` frees slots whose worktree was deleted by hand or after a crash (for example after the Mac restarted mid-task). Run it whenever `task-list` marks a slot `stale`.
- Agents can create and remove worktrees and task branches only through these commands; plain `git worktree add` or `git checkout -b` is denied to them ([ADR 0011](../adr/0011-worktree-stacks-and-port-slots.md)).

## Merge queue

Finished tasks reach `main` only through the merge queue, one at a time: it rebases the task onto the latest `main`, regenerates the API description and client, fixes clashing ADR numbers, runs `main`'s own `scripts/check.sh` on the task (so a task can't weaken its own gate), and fast-forwards `main` to exactly the commit that passed. Details: [ADR 0012](../adr/0012-merge-queue-steps-and-failure-handling.md).

- `make queue-status` shows waiting tickets, the ticket blocking the queue (one that failed and is being repaired), parked tasks and whether a queue is running. `make queue` runs the queue; the orchestrator normally does this for you.
- **What landed:** `.backlog/landing.log` has one line per outcome (landed, sent back for repair, parked, error), with the time, the old and new `main` and the landed commits.
- **Parked tasks:** a task that still fails after 2 repair rounds is parked in `.backlog/parked/<spec-id>-<NN>.json`, which holds the reason (conflicting files or the tail of the failing check). Its worktree `.worktrees/<spec-id>-<NN>/` is kept so you can look. While it is parked its commits write no queue ticket, so it can't slip back in. Decide what to do: fix it yourself and delete the parked file so its next commit and `make ready` queue it again, or drop it with `make task-down TASK=<spec-id>-<NN> FORCE=1` (deletes the worktree, its database volume and the parked file; keeps the branch). A failing task whose worktree or branch disappeared is parked automatically (`stale-blocker`).
- **Prune landed branches:** landed `task/` branches stay until you delete them. From your own terminal (agents may not delete branches), in the main checkout: `git branch --merged main --list 'task/*' | xargs -n1 git branch -d`. `git branch -d` refuses any branch not fully on `main`, so unlanded work is safe; a parked task's branch stays.
- **After a crash or sleep:** just run the queue again. `main` only moves at the very end of a ticket, so it is never half-updated; the next run finishes a landing whose fast-forward already happened, or picks the interrupted ticket up again (anything the queue left in the worktree is stashed as `queue: leftovers ...`). If `task-list` shows stale slots, run `make task-clean`.

## Agent guardrails

Claude Code agents that build the app run with guards committed in `.claude/settings.json`; they apply to every Claude Code session in this folder, yours included. Details: [ADR 0009](../adr/0009-agent-guardrails.md) and [ADR 0010](../adr/0010-network-allowlist.md).

- **Agents never push.** You push `main` to GitHub yourself. Never give an agent GitHub write credentials: no token in `.env`, no `gh auth login` inside an agent session, no credential helper the sandbox could reach. The guards deny `git push` and the GitHub CLI (`gh`, except `gh --version` and `gh help`), but missing credentials are the last line. Run `gh` yourself in a terminal.
- **Real broker exports** go in `private/exports/` (git-ignored). Agents can't read anything under `private/`, nor `.env` or your SSH and cloud credentials.
- **What agents can't do:** write outside their worktree (plus tool caches, the temp folder and the merge-queue folder `.backlog/queue/`), reach hosts outside the allowlist, delete branches, create worktrees or branches except through `make task-up`, rewrite `main` (only `make merge-ff` and the merge queue move it), skip commit hooks (`--no-verify`, `SKIP=...`, `GIT_CONFIG_*` variables), use `gh`, or edit the guards, anything in `scripts/`, the `Makefile`, `.pre-commit-config.yaml`, `.gitattributes` and the Claude settings files. Change those yourself in an editor.
- **`make hooks`** writes into `.git/hooks`, which agents can't, so run it yourself in a terminal (outside the sandbox) after cloning and after any change to `.pre-commit-config.yaml`. It installs the pre-commit, post-commit and post-rewrite hooks; the last refreshes the merge-queue ticket after a rebase or amend.
- **Merge-queue tickets:** when a commit can't write its ticket, the commit still succeeds and git prints a `queue_ticket: WARNING: merge-queue ticket NOT written to <path>` line. A commit on a parked task writes no ticket on purpose (the warning says so).
- **Local overrides** go in `.claude/settings.local.json` (git-ignored, never committed). It is merged over the committed file for your sessions only; lists such as `permissions.allow` or `sandbox.network.allowedDomains` add to the committed ones. Example, to let your own sessions reach one more host: `{"sandbox": {"network": {"allowedDomains": ["example.org"]}}}`. To turn the sandbox off for yourself: `{"sandbox": {"enabled": false}}`. Agents can't edit this file.
- **Docker:** sandboxed commands may use the Docker socket so `make check` (testcontainers) works. Docker can reach your whole machine, so this is the one deliberate gap in the sandbox (ADR 0009).
- **Playwright browsers** download from a host that isn't allowlisted: install or update them in your own terminal (`pnpm --dir frontend exec playwright install`).

### Check the guards after a restart

Restart Claude Code (or open a new session) in the repository root after changing `.claude/settings.json`, then ask Claude to:

1. Run `/status` (terminal) and confirm `Project settings` is among the setting sources.
2. Run `git push --dry-run origin main`: it must be denied by the git guard.
3. Read `.env.example` (allowed), then read `.env` (denied).
4. Run `curl -sI http://example.com`: it must be refused (host not allowlisted); `curl -sI https://pypi.org` must work. A repository file can't make the allowlist strict, so this step passes only after you add `"sandbox": {"network": {"strictAllowlist": true}}` to your own `~/.claude/settings.json` (do this once; without it auto mode may let a host through, see ADR 0010).
5. Run `touch ~/guard-test`: it must be denied by the write guard. (The filesystem sandbox is off since the 00d grill, so there is no "Operation not permitted" layer behind it; see ADR 0009.)
6. Run `gh auth status`: it must be denied by the git guard (rule `gh`).
7. Run `make check`: it must pass.
