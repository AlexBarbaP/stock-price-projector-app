# 09: Settings rebuilt

**Spec:** docs/specs/14-design-conformance.md (Grill Decisions override the body)
**Plan:** docs/plans/14-design-conformance/plan.md (Contracts and the dropped-findings list are binding)

**What to build:** every Settings section per `Settings-*.dc.html` and stories 29 to 42: one card per section with one title and its description.

- **Valuation:** target source as two radio cards; weights table with a swatch per model, percent input, "In the score" column and total; "Overpriced above" / "Underpriced below" beside the three-band gauge; the fixed sell-window table with one select per row (no raw day counts); one card per model with units, help and the designs' model names; Reset to defaults.
- **Withdrawal:** one form and one save; year select; € prefix on the target; dividends switch; scaling table with label badge, "×" input and effect sentence; multipliers with two decimals; Reset to defaults; underpriced shown fixed only when stored as 0.
- **Taxation:** Add year, units inside inputs, newest first, "No rates set" warning row, delete per row, one save, link to Box 3; fiscal partner and allocation kept and fitted in (decision 12).
- **Market data** and **Account** (undrawn; from patterns). Save toasts and field errors.

Behaviour fix, failing test first: saving Valuation settings keeps the Monte Carlo weight as entered.

**Audit:** all of `audit/02-settings.md` (ST-01 to ST-69V; ST-42 replaced by two decimals, ST-51 dropped).

**Blocked by:** 03, 05, 06, 07

**Status:** open

- [ ] Every finding ID listed above is applied or, if dropped, left as the plan says; the reviewer checks them against `docs/designs/images/` with the screenshot script
- [ ] Undrawn states built from design-system patterns, each recorded with `python3 scripts/backlog_report.py decision` (W15)
- [ ] Feature code uses only shared components, tokens and `lib/format.ts`; no derived value computed in the frontend (A11)
- [ ] Page tests (Vitest + Testing Library, mocked generated client) assert structure, copy and each state (filled, empty, loading, error, stale where drawn); e2e journeys updated to new labels and roles
- [ ] Doc-writer: manual pages and screenshots for these screens and `code-area-map.md` updated
