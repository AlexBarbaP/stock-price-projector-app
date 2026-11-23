# 04: Taxation section in Settings: rates table per year

**Spec:** docs/specs/07-box3-tax-estimate.md (Grill Decisions override the body)
**Plan:** docs/plans/07-box3-tax-estimate/plan.md (see the design-deviation rows in "Decisions recorded at planning")

**What to build:** the Taxation (Box 3) section of the Settings screen from the approved D02 design. It is an editable table of years with deemed return %, tax-free allowance per person €, rate %, plus the two added columns: **Fiscal partner** (yes/no) and **Your allocation %** (shown and editable only with a partner). The design deviation is recorded in the plan. Users can add a year. It uses only the generated client; validation messages come from the API's problem details.

**Blocked by:** 02

**Status:** open

- [ ] The table lists the years from `GET /box3/rates`. Adding or editing a year calls `PUT /box3/rates/{year}`, and the "Settings saved" toast appears
- [ ] Percentages are shown and entered as %, and sent as the fractions the API expects (a presentation conversion only)
- [ ] An API validation error is shown on the field it names
- [ ] With no rates yet, an empty state explains that rates are entered per year from the Belastingdienst's published figures
- [ ] Component tests (Vitest + Testing Library, generated client mocked, synthetic data): list, add, edit, partner toggling the allocation field, validation error
- [ ] Manual (Settings › Taxation) and `code-area-map.md` updated (doc-writer)
