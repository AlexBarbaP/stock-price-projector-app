# 03: Shell and chart theme

**Spec:** docs/specs/14-design-conformance.md (Grill Decisions override the body)
**Plan:** docs/plans/14-design-conformance/plan.md (Contracts and the dropped-findings list are binding)

**What to build:**

- **Shell.** 240px sidebar on the sidebar token; app icon and "Stock Price Projector"; lucide icons on every entry; the active entry with bar, fill and weight, matched by route prefix (Box 3 under Wallet, a Symbol under Search symbols); unread badge on the unread token; a footer group with "Search symbols", the signed-in identifier (kept, decision 1) and Log out as a quiet row; "Coming soon" keeps today's treatment (decision 3). Content column fluid to 1440px with the designed padding. Favicon and document title from the app icon.
- **Chart theme.** One ECharts theme from the chart tokens (Plex fonts, muted axis text, euro axes with Dutch grouping, model colours, band fills, SVG renderer), registered once; every existing chart uses it and keeps its table alternative. Chart layouts stay with their screen tasks.

**Audit:** `audit/01-shell-dashboard.md` SH-05 to SH-24 (sections 2.1 to 2.10; SH-14 and SH-17 dropped); DS-40, DS-41.

**Blocked by:** 02

**Status:** open

- [ ] Every finding ID listed above is applied or, if dropped, left as the plan says; the reviewer checks them against `docs/designs/images/` with the screenshot script
- [ ] Undrawn states built from design-system patterns, each recorded with `python3 scripts/backlog_report.py decision` (W15)
- [ ] Feature code uses only shared components, tokens and `lib/format.ts`; no derived value computed in the frontend (A11)
- [ ] Page tests (Vitest + Testing Library, mocked generated client) assert structure, copy and each state (filled, empty, loading, error, stale where drawn); e2e journeys updated to new labels and roles
- [ ] Doc-writer: manual pages and screenshots for these screens and `code-area-map.md` updated
- [ ] Shell test: the active entry for `/box3` is Wallet and for a Symbol page is Search symbols; footer order; unread badge
- [ ] Chart theme test: the theme is registered and the euro axis formatter gives Dutch grouping
