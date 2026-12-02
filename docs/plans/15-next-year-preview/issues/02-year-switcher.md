# 02: Year switcher and the Next-year preview on the Withdrawal plan screen, with the e2e journey

**Spec:** docs/specs/15-next-year-preview.md (Grill Decisions override the body)
**Plan:** docs/plans/15-next-year-preview/plan.md (Contracts are binding)

**What to build:** the Withdrawal plan screen gets a year switcher at the top with this year and next year (from `GET /withdrawal/years`, never the browser clock), this year selected. This year's tab is the plan exactly as today. Next year's tab shows the Next-year preview: twelve months with their amounts, the Yearly target and the total, a link to edit the target in Withdrawal settings, and a note that from 1 January each month's real amount follows the valuation at the time. With `prefilled` it says "Using 2026's target — no target set for 2027 yet" (years from the response) with the settings link; with `no-target` it reuses the current no-target empty state pattern. No ETFs, shares or limit prices. The F35 notice shows on both tabs.

**Blocked by:** 01

**Status:** open

- [ ] Switcher built from the shared `SegmentedControl`; the selected tab lives in the route search as `view=next-year` (absent means this year), so a reload keeps it
- [ ] Preview built from D00 components (Card, Table, Alert, EmptyState, `AdviceNotice`, `SETTINGS_LINK`); every amount and the total shown verbatim from the API, no arithmetic in the component (A11)
- [ ] Only the next-year tab calls the new endpoint; the existing plan, history, Baseline comparison and Longevity projection queries stay on this year's tab
- [ ] Component tests (Vitest + Testing Library, client mocked): switcher shows the years from `/withdrawal/years`; this year selected by default and its existing tests unchanged; next year shows twelve months, target, total, settings link and the valuation note; the prefilled label; the empty state; the F35 notice on both tabs; `view=next-year` opens the next-year tab
- [ ] Playwright (journey 3 file or a new journey spec beside it): set next year's target in Withdrawal settings (restore any previous target in `finally`), open the Withdrawal plan, switch to next year, see twelve months adding up to the target
- [ ] F36 timing: the Playwright test measures from clicking the next-year tab to twelve month rows visible and asserts under 1 s
- [ ] A decision-log row (`backlog_report.py decision`) for each state built without a drawn design (W15): the preview, the prefilled label, the loading state
- [ ] Doc-writer: `docs/manual/withdrawal.md` (the switcher and reading the preview), `docs/manual/e2e-journeys.md` if a journey changes, and the `frontend/src/features/withdrawal/` row of `docs/manual/code-area-map.md`
