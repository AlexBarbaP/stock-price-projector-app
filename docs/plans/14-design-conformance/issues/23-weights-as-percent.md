# 23: Consensus weights as percentages that total 100%

**Spec:** docs/specs/14-design-conformance.md (stories 31 and 32)
**Plan:** docs/plans/14-design-conformance/plan.md
**Owner decision (2026-11-29):** option 2 — percent inputs that must total 100%, stored exactly as entered. Recorded in .backlog/14/decisions.jsonl.
**Background:** .backlog/14/reviews/M2.md (weights deviation note), .backlog/14/reviews/09-r1.md (N1), the task-09 decision on weights.

**What to build:**

- **Backend (valuation):** consensus weights are stored as percentages (Decimal, 2 dp) that must sum to exactly 100 when saved; a save that does not total 100 is refused with a 422 problem naming the total. The consensus uses them as shares (weight / 100). A model at 0 stays excluded. Monte Carlo keeps its rule (in the targets, never in the score).
- **One-time conversion** of the stored weights to percentages: each weight / sum × 100, rounded to 2 dp half-even, with the rounding remainder added to the largest weight so the stored set totals exactly 100.00 (1/1/1 becomes 33,34 / 33,33 / 33,33, largest-first tie-break by model order). Defaults and Reset to defaults use percentages that total 100. This is a data update, not a destructive migration; nothing is dropped.
- **Settings > Valuation weights table:** a "%" input per model as the design shows, the Total row showing the API total, Save disabled with the error "Weights must total 100%" (shown in the design's error style) while the total is not 100. The "In the targets" and "In the score" columns keep showing the API shares. Values are saved exactly as typed.

**Blocked by:** None

**Status:** open

- [ ] API test: a save totalling 100 is stored as sent; a save totalling 99,99 or 100,01 is a 422 with the total in the problem (failing first, mutation check)
- [ ] Conversion test: 1/1/1/0 becomes 33,34/33,33/33,33/0 and the consensus result for a fixed input is unchanged within rounding
- [ ] Consensus test: shares from percentages equal the old relative shares
- [ ] Page test: "%" inputs, Total row, Save disabled with the error until the total is 100; a valid save sends the typed values unchanged
- [ ] Doc-writer: glossary (weights in percent), valuation manual, a short ADR or ADR update recording the owner's choice

**Added 2026-11-29 (review 15-r1):** the Settings consensus-weights table is cut off at 1440px on main (since 80a74ff). The rebuilt table must fit at 1440px with no sideways scroll; check it with the screenshot script.
