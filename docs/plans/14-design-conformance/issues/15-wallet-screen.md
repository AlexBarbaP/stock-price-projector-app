# 15: Wallet tables, filters, transaction sheet and delete dialog rebuilt

**Spec:** docs/specs/14-design-conformance.md (Grill Decisions override the body)
**Plan:** docs/plans/14-design-conformance/plan.md (Contracts and the dropped-findings list are binding)

**What to build:** stories 74 to 82: Holdings and Transactions in table cards with a totals row; an "Import CSV" header action and no "Manage symbols"; filters "All symbols / All types / All sources" with one date-range control; type and source badges; pen and bin icon actions; "Load more" kept (G8); the add/edit sheet (type toggle, two-by-two grid, € prefixes, help lines, read-only Amount, subtitle, close, footer, "Add transaction"); "You hold N shares."; the delete dialog naming the transaction with a destructive button; one empty Wallet card. The Performance section is ticket 16.

Behaviour fixes, each with a failing test first: an empty or invalid form shows plain field errors and Save stays disabled; the Symbol select shows its error state; an oversell is refused under Quantity before saving, using the existing preview endpoint.

**Audit:** `audit/06-wallet.md` WA-01 to WA-65V (WA-23, WA-60 and the range and page-count part of WA-36 dropped by G8; WA-08 position only).

**Blocked by:** 03

**Status:** open

- [ ] Every finding ID listed above is applied or, if dropped, left as the plan says; the reviewer checks them against `docs/designs/images/` with the screenshot script
- [ ] Undrawn states built from design-system patterns, each recorded with `python3 scripts/backlog_report.py decision` (W15)
- [ ] Feature code uses only shared components, tokens and `lib/format.ts`; no derived value computed in the frontend (A11)
- [ ] Page tests (Vitest + Testing Library, mocked generated client) assert structure, copy and each state (filled, empty, loading, error, stale where drawn); e2e journeys updated to new labels and roles
- [ ] Doc-writer: manual pages and screenshots for these screens and `code-area-map.md` updated
