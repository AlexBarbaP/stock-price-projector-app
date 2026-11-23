# 12: "Market data" Settings section

**Spec:** docs/specs/03-symbols-market-data.md (Grill Decisions override the body)
**Plan:** docs/plans/03-symbols-market-data/plan.md ("Shared contract for tickets 01–12" is binding)

**What to build:** A "Market data" section in 01's Settings shell, built to design D02: minimum quote refresh interval (minutes) and daily job time (HH:MM, Europe/Amsterdam), loaded with `GET /settings/market-data` and saved with `PUT /settings/market-data`, with the saved toast and validation errors from the problem details.

**Blocked by:** 06, 07, 10

**Status:** open

- [ ] Vitest + Testing Library: loads current values; saving shows the toast; a 422 problem shows the field error; validation messages come from the API, not the component.
- [ ] Doc-writer: manual Settings page lists the Market data section.
