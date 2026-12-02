# 04: Cleanup: Next-year preview follow-ups

**Spec:** docs/specs/15-next-year-preview.md
**Source:** leftovers 1, 2, 4, 5, 6 and 7 in `.backlog/15/leftovers.jsonl` (main checkout); reviews `.backlog/15/reviews/01-r1.md`, `02-r1.md`, `M1.md`.

**What to build:** fix each item below. Keep the architecture rules (thin frontend, generated client only, Decimal money, ADR 0004 rounding, glossary). An item that turns out larger than its estimate or needs an owner decision: log it again as a leftover with the reason and move on.

1. **Tiny-target examples** (L1): add fixed domain examples for targets 0.07 and 0.42 EUR (floored months, December ≥ 0, exact sum) in `backend/tests/withdrawal/test_next_year_preview.py`. Correct the comment at `backend/src/app/withdrawal/domain/next_year_preview.py:65-67` if it says "under 0.11"; the ranges are 0.07–0.10, 0.18–0.21, 0.31–0.32 and 0.42–0.43.
2. **One `_eur` helper** (L2): the withdrawal HTTP adapters define `_eur` three times (`http.py`, `baseline_http.py`, `next_year_http.py`); share one in the withdrawal inbound adapters.
3. **Half-even pinned** (L4): a domain test that fails under round-half-up, e.g. 12.30 → eleven × 1.02 and December 1.08 (check the numbers).
4. **Year boundary consistency** (L5): across Amsterdam midnight on 31 December the switcher tab can show one year while the preview card shows the next. Make the switcher and the card agree, e.g. the next-year tab label uses the preview response's `year` once loaded, or the preview query is keyed on the years response's `current`. No browser clock.
5. **Month label from the API** (L6): `NextYearPreview.tsx:101` parses the API `month` string with a user-input number parser and a `?? 0` fallback. Use a plain date/month formatter (existing `lib` helpers) with no silent fallback.
6. **Small UI tidy** (L7): give the next-year tab header the same year line pattern as this year's (or record why not); remove the duplicated no-target empty state by sharing it; drop the unused `PlanView` export; move or share `time_call` so the withdrawal API test does not import from `tests.valuation`; remove the `as never` cast in `WithdrawalSection.test.tsx`.

**Acceptance:** each item fixed with a test where behaviour changes (mutation-checked); `make check` green.
