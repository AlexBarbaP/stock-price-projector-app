# Architecture decision records

One ADR per decision, numbered in order: `NNNN-short-title.md`. Copy [template.md](template.md). Never rewrite an accepted ADR; supersede it with a new one and update its status. Add each new ADR to the index below.

| # | Title | Status |
| --- | --- | --- |
| [0001](0001-modular-monolith-hexagonal-modules.md) | Modular monolith with hexagonal modules | accepted |
| [0002](0002-accessibility-best-effort.md) | Accessibility is best effort | accepted |
| [0003](0003-shared-kernel-contents.md) | Shared kernel contents | accepted |
| [0004](0004-rounding-policy.md) | Rounding policy | accepted |
| [0005](0005-one-schema-per-module.md) | One Postgres schema per module | accepted |
| [0006](0006-code-first-openapi-generated-client.md) | Code-first OpenAPI and a generated TypeScript client | accepted |
| [0007](0007-gate-tiers-and-omissions.md) | Gate tiers and deliberate omissions | accepted |
| [0008](0008-merge-queue-ticket-format.md) | Merge-queue ticket format | accepted |
| [0009](0009-agent-guardrails.md) | Agent guardrails and what they deny | accepted |
| [0010](0010-network-allowlist.md) | Network allowlist | accepted |
| [0011](0011-worktree-stacks-and-port-slots.md) | Worktree stacks and port slots | accepted |
| [0012](0012-merge-queue-steps-and-failure-handling.md) | Merge queue steps and failure handling | accepted |
| [0013](0013-project-skills-wrap-matt-pocock-skills.md) | Project skills wrap Matt Pocock's skills for local files | accepted |
| [0014](0014-plan-file-format.md) | Plan file format | accepted |
| [0015](0015-orchestrator-roles-and-models.md) | Orchestrator roles and models | accepted |
| [0016](0016-hard-stop-rules.md) | Hard-stop rules | accepted |
| [0017](0017-backlog-layout-and-run-state.md) | `.backlog/` layout and run state | accepted |
| [0018](0018-per-request-transaction-commits-before-response.md) | One transaction per request, committed before the response | accepted |
| [0019](0019-server-side-sessions.md) | Server-side sessions | accepted |
| [0020](0020-endpoints-are-protected-by-default.md) | Endpoints are protected by default | accepted |
| [0021](0021-registries-extend-shell-dashboard-settings.md) | Registries extend the navigation, Dashboard and Settings | accepted |
| [0022](0022-transactional-outbox-for-domain-events.md) | Transactional outbox for domain events | accepted |
| [0023](0023-redact-exception-values-in-logs.md) | Redact exception values in logs | accepted |
| [0024](0024-bulk-session-deletion-in-login-and-change-password.md) | LogIn and ChangePassword delete Sessions in bulk | accepted |
| [0025](0025-unhandled-errors-reported-through-notifications-interface.md) | Unhandled errors are reported through the notifications interface | accepted |
| [0026](0026-mark-all-notifications-read-in-one-update.md) | MarkAllRead updates all unread Notifications in one statement | accepted |
| [0027](0027-stepwise-backfill-commits-outside-the-provider-call.md) | A Backfill commits in steps and keeps the provider call outside any transaction | accepted |
| [0028](0028-daily-price-job.md) | Daily price job: trading days, catch-up and idempotency | accepted |
| [0029](0029-one-ledger-aggregate-per-symbol-fees-outside-cost-basis.md) | One ledger aggregate per Symbol; fees outside the cost basis | accepted |
| [0030](0030-in-process-market-data-scheduler.md) | In-process scheduler (APScheduler 3.x) for market data jobs | accepted |
| [0031](0031-yahoo-finance-adapter-and-recorded-responses.md) | Yahoo Finance adapter and recorded responses | accepted |
| [0032](0032-symbol-lock-port-and-advisory-lock.md) | A `SymbolLock` port backed by a Postgres advisory lock | accepted |
| [0033](0033-selectable-fake-market-data-provider.md) | Selectable fake market data provider for e2e | accepted |
| [0034](0034-provider-resilience.md) | Provider resilience: retries, breaker and budget | accepted |
| [0035](0035-echarts-for-price-charts.md) | ECharts for price charts, wrapped directly and loaded lazily | accepted |
| [0036](0036-import-previews-are-command-side-use-cases.md) | Import preview use cases sit on the command side | accepted |
| [0037](0037-yahoo-coverage-of-example-isins.md) | Yahoo coverage of example ISINs | accepted |
| [0038](0038-import-confirm-spans-several-ledger-aggregates.md) | Import confirm spans several ledger aggregates | accepted |
| [0039](0039-holding-movements-ordered-by-event-id-with-tombstones.md) | Holding movements are ordered by event ID, deleted ones leave a tombstone | accepted |
| [0040](0040-box3-estimate-rule-and-fiscal-partner-split.md) | Box 3 estimate rule and the fiscal partner split | accepted |
| [0041](0041-opt-in-catch-up-for-new-subscriptions.md) | Opt-in catch-up for new subscriptions | accepted |
| [0042](0042-isin-search-follows-up-with-a-name-search.md) | An ISIN search follows up with a name search for the fund's other listings | accepted |
| [0043](0043-missing-product-gets-a-listing-suggestion.md) | A missing product gets a one-click listing suggestion, not an automatic add | accepted |
| [0044](0044-valuation-model-conventions.md) | Valuation model conventions | accepted |
| [0045](0045-monte-carlo-generator-and-seeding.md) | Monte Carlo generator and seeding | accepted |
| [0046](0046-valuation-settings-document-and-no-op-update.md) | Valuation settings: one document row, and a no-change update publishes nothing | accepted |
| [0047](0047-projection-cache-key-and-payload.md) | Projection cache key and payload | accepted |
| [0048](0048-label-board-and-who-announces-label-changes.md) | Label board and who announces label changes | accepted |
| [0049](0049-withdrawal-keeps-its-own-label-types.md) | Withdrawal keeps its own label types; weighted score rounded half-even | accepted |
| [0050](0050-withdrawal-year-and-withdrawal-settings-as-two-aggregates.md) | Withdrawal year and Withdrawal settings as two aggregates | accepted |
| [0051](0051-historical-targets-and-monte-carlo-backtest-sampling.md) | Historical targets and Monte Carlo backtest sampling | accepted |
| [0052](0052-plan-snapshots-deduplicated-by-inputs-fingerprint.md) | Plan snapshots deduplicated by inputs fingerprint | accepted |
| [0053](0053-daily-recalculation-chain.md) | Daily recalculation chain: per-day trigger, net-change catch-up, dedup keys, step metrics | accepted |
| [0054](0054-pure-model-work-runs-in-a-compute-executor.md) | Pure model work runs in a compute executor | accepted |
| [0055](0055-quoted-closes-stored-beside-adjusted-closes.md) | Quoted closes stored beside adjusted closes | accepted |
| [0056](0056-designs-are-the-source-of-truth-for-the-ui.md) | Designs are the source of truth for the UI, with recorded exceptions | accepted |
| [0057](0057-one-echarts-theme-with-the-svg-renderer.md) | One ECharts theme, registered once, with the SVG renderer | accepted |
| [0058](0058-consensus-weights-are-percentages-totalling-100.md) | Consensus weights are percentages that total 100 | accepted |
