# Stock Price Projector

A personal web app that plans when, how much and at what price to sell ETFs to fund withdrawals. One user, run on the owner's laptop. The app never places orders: it suggests prices and amounts, the owner places the orders at the broker and records the sale.

What it does:

- Keeps the wallet's full transaction history (manual entry or DEGIRO / Interactive Brokers CSV import): holdings, cost, gains, performance and a Box 3 tax estimate.
- Projects a **low / fair / high** price for each ETF over a chosen **sell window**, from four models compared side by side over a chosen **analysis period**, and labels the ETF overpriced, on price or underpriced.
- Keeps a rolling monthly **withdrawal plan** toward a yearly target: sell the most overpriced ETFs first, more when prices are high, skip underpriced ones.
- Re-runs the numbers after each daily price update and sends notifications.

Why and what in detail: [docs/prd/](docs/prd/) and [docs/specs/](docs/specs/). Spec status: [docs/BACKLOG.md](docs/BACKLOG.md).

## Stack

- **Backend** ([backend/](backend/)): Python 3.14, FastAPI, Pydantic v2, async SQLAlchemy, Alembic, PostgreSQL; managed with uv. A modular monolith with hexagonal modules per bounded context (`identity`, `marketdata`, `portfolio`, `taxation`, `valuation`, `withdrawal`, `notifications`). See [ADR 0001](docs/adr/0001-modular-monolith-hexagonal-modules.md).
- **Frontend** ([frontend/](frontend/)): Vite, React, TypeScript (strict), TanStack Router and Query, Tailwind v4, shadcn/ui; managed with pnpm. The API client is generated from [openapi.json](openapi.json).
- **Runtime**: Docker Compose (db, api, web), all bound to localhost.

## Prerequisites

Docker with Compose, make, uv, pnpm, Node 26 ([.nvmrc](.nvmrc)), Python 3.14 ([.python-version](.python-version)), gitleaks (`brew install gitleaks`) and the Playwright browsers (for `make gate`).

## Getting started

```sh
cp .env.example .env   # adjust values; .env is git-ignored
make hooks             # install the git hooks
make up                # start db, api and web; the api migrates on start
```

Open `http://localhost:8080` (`WEB_PORT`) and register the account. `make down` stops the stack; data stays in the database volume.

For development, `make dev` runs the database in Compose and the API (with reload) and Vite on the host. Open `http://localhost:5173`.

## Common commands

| Command                                       | What it does                                                                                   |
| --------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| `make up` / `make down`                       | Start or stop the Compose stack                                                                |
| `make dev`                                    | Database in Compose, API and Vite on the host with reload                                      |
| `make check`                                  | Fast gate: lint, types, all tests, secret scan, codegen no-diff                                |
| `make gate`                                   | `make check` with coverage, then Playwright against a throwaway stack; writes `gate-report.md` |
| `make test-backend` / `make test-frontend`    | pytest / Vitest                                                                                |
| `make lint` / `make typecheck`                | ruff, ESLint, Prettier / pyright strict, tsc                                                   |
| `make codegen`                                | Regenerate `openapi.json` and the TypeScript client after an API change                        |
| `make db-migrate` / `make db-seed`            | Run per-module migrations / load a small seed                                                  |
| `make db-backup` / `make db-restore FILE=...` | Dump to `BACKUP_DIR` / restore a dump                                                          |

The full list, including the agent build targets (task worktrees, merge queue), is in [CLAUDE.md](CLAUDE.md).

## Documentation

- [docs/manual/](docs/manual/README.md): user manual, screen by screen, plus running, backups and quality gates.
- [docs/adr/](docs/adr/): architecture decision records.
- [docs/GLOSSARY.md](docs/GLOSSARY.md): domain terms, used as written in code and tests.
- [docs/context-map.md](docs/context-map.md): bounded contexts, their events and relationships.
- [docs/plans/](docs/plans/): implementation plans and tickets per spec.

## How it is built

The app is built by Claude Code agents through a spec-driven workflow: `/spec` → owner approval → `/plan` → `/build` → `/milestone`. Each task runs in its own worktree and stack and reaches `main` only through a local merge queue. Guardrails, architecture tests and the workflow rules are described in [CLAUDE.md](CLAUDE.md) and [docs/manual/build-workflow.md](docs/manual/build-workflow.md).

## Data and privacy

`private/` is git-ignored and holds real broker exports; it is never read by tooling or committed. Tests, seeds and fixtures use fake data only. Never commit `.env` or any secret.
