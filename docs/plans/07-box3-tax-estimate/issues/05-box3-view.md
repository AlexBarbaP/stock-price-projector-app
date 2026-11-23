# 05: Box 3 view reached from the Wallet

**Spec:** docs/specs/07-box3-tax-estimate.md (Grill Decisions override the body)
**Plan:** docs/plans/07-box3-tax-estimate/plan.md (see the design-deviation rows in "Decisions recorded at planning")

**What to build:** the Box 3 estimate page from the approved D07 design (https://claude.ai/artifact/TjQNhHWQXAmmVEHoFXSCpS), linked as "Box 3 estimate" from the Wallet header. It has:

- a year picker, from the first transaction's year to the current year;
- a header marked "Estimate";
- the holdings table on 1 January (Symbol, Shares, **Last close on or before 1 Jan**, Value) with its total;
- the calculation card, showing the steps from the API: value − allowance (× 2 with a fiscal partner) = base × deemed return × rate = household tax, then "Your share (s %)";
- a link "Edit rates for <year> in Settings";
- the missing-rates state ("No Box 3 rates for <year> yet — add them in Settings") and the price-missing state.

It uses only the generated client, and the UI does no maths.

**Blocked by:** 03, 04

**Status:** open

- [ ] The price column is labelled "Last close on or before 1 Jan" and shows the close's date, not D07's "Price on first trading day" (design deviation)
- [ ] The partner lines (doubled allowance, household tax, your share) appear only when the year has a fiscal partner
- [ ] "Estimate" is unmistakable in the header and on the tax figure
- [ ] Missing rates: the value and breakdown are shown, with no tax and a link to Settings. Price missing: the row is marked and there is no tax
- [ ] The estimate query is invalidated after transaction mutations and the import confirm (if spec 05 has landed), and after a rates save
- [ ] Component tests (Vitest + Testing Library, generated client mocked, synthetic data): filled estimate, with partner, missing rates, price missing, year change
- [ ] Manual (Box 3 page) and `code-area-map.md` updated (doc-writer)
