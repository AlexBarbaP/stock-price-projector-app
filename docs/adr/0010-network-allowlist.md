# 0010. Network allowlist

- **Status:** accepted
- **Date:** 2026-11-22

## Context

Agents run unattended at High autonomy (W21). A shell command that can reach any host can leak data, call paid services or fetch code nobody reviewed. The agentic workflow PRD's Parameters table names the allowed hosts: package registries (PyPI, npm), Docker Hub / GHCR, GitHub (read only), the Anthropic API, and Yahoo Finance (only to record adapter responses). Spec 00c Grill Decision 7 puts the list in the committed `.claude/settings.json`, so every session in the repository gets it.

## Decision

The Claude Code sandbox (`sandbox.enabled`, see [ADR 0009](0009-agent-guardrails.md)) routes every sandboxed shell command's outbound traffic through its proxy, and `sandbox.network.allowedDomains` lists exactly these hosts (exact names, every port, no wildcards):

| Purpose | Hosts |
| --- | --- |
| PyPI (uv) | `pypi.org`, `files.pythonhosted.org` |
| npm (pnpm) | `registry.npmjs.org` |
| Docker Hub / GHCR | `registry-1.docker.io`, `auth.docker.io`, `production.cloudflare.docker.com`, `ghcr.io`, `pkg-containers.githubusercontent.com` |
| GitHub, read only | `github.com`, `api.github.com`, `codeload.github.com`, `objects.githubusercontent.com` |
| Anthropic API | `api.anthropic.com` |
| Yahoo Finance (recording adapter responses only) | `query1.finance.yahoo.com`, `query2.finance.yahoo.com`, `fc.yahoo.com` |
| ISIN lookup (yfinance, recording adapter responses only) | `markets.businessinsider.com` |

The single source is `network_allowlist` in `.claude/hooks/guard-config.json`. `backend/tests/guards/test_claude_settings.py` fails unless the settings file, that config and the table above list the same hosts in the same order.

Notes on the list:

- **GitHub is read only by credentials, not by host.** The proxy filters by host name, not HTTP method. Writes are stopped because agents hold no GitHub write credentials (the manual says so), `~/.config/gh` and `~/.git-credentials` are read-denied (secret-read guard and sandbox), and `git push` is denied by the git guard and a permission rule. `uploads.github.com` and `gist.github.com` are not on the list.
- **Docker Hub / GHCR** matter only to sandboxed tools that talk to a registry themselves. Image pulls for testcontainers and Compose are made by the Docker daemon, which runs outside the sandbox.
- **Local traffic is not on the list.** Claude Code sets `NO_PROXY` so sandboxed commands reach `localhost` directly; `sandbox.network.allowLocalBinding: true` (macOS) allows that, which testcontainers (mapped database ports), the Vite dev server and Playwright against the throwaway gate stack need.
- **Not on the list:** Playwright's browser CDN (`cdn.playwright.dev`, `playwright.download.prss.microsoft.com`). Browsers are installed once by the owner (`pnpm exec playwright install`) outside an agent session; a sandboxed install fails. Telemetry hosts, other package mirrors and every other site are not allowlisted either.
- **Hosts outside the list:** `sandbox.network.strictAllowlist` (deny instead of prompting) can't be set from a repository file, only from user or managed settings. Without it the permission mode decides: `dontAsk` denies, manual modes ask the owner, auto mode lets the classifier allow hosts it judges the command needs, and `bypassPermissions` allows. This was observed on activation (2026-11-22): in an auto-mode session a sandboxed `curl http://example.com` got through while writes outside the worktree were refused. So the list is a hard boundary only with `strictAllowlist: true`, which the owner sets once in `~/.claude/settings.json` (or managed settings); the manual's checklist says how to confirm it.
- **In-process tools** (`WebFetch`, `WebSearch`) are not sandboxed; they follow permission rules and prompts, not this list.
- **Update 2026-11-24 (spec 03, task 03-03, hard stop `03-2`, owner chose option B):** two hosts were added for the Yahoo adapter's recording run. `fc.yahoo.com` joins the Yahoo Finance group: it is yfinance's cookie host, contacted on a cold session. `markets.businessinsider.com` is a new group, `isin_lookup`: yfinance uses it to look up the ISIN for name and ticker search results. Both are for recording adapter responses only, like the other Yahoo hosts.

## Consequences

- Adding a host is a reviewed change: update `guard-config.json`, `.claude/settings.json` and this table together, or the test fails. Agents can't do it themselves: the hook folder and settings file are edit-denied.
- A new dependency source (another registry, a new data API) needs this ADR superseded or amended first.
- The owner can widen the list for their own sessions in the git-ignored `.claude/settings.local.json` (arrays merge across settings files); that never reaches other sessions or worktrees started from a fresh clone.
