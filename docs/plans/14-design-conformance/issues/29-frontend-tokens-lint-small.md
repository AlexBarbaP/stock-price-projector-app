# Cleanup: tokens, lint rule gaps, formats, screenshots and small UI fixes

**Spec:** docs/specs/14-design-conformance.md
**Plan:** docs/plans/14-design-conformance/plan.md
**Source:** leftovers logged during the spec 14 build (`.backlog/14/leftovers.jsonl` in the main checkout); reviews in `.backlog/14/reviews/`.

**What to build:** fix each item below. Keep the architecture rules (thin frontend, additive backend fields, Decimal money, module boundaries, glossary). An item that turns out larger than its estimate, needs a new dependency, a destructive migration or an owner decision: log it again as a leftover with the reason and move on; do not stretch the task.

- [ ] **L1** (from task 01, ~30 lines): Raw-palette lint rule gaps: eslint-disable, named CSS colours, split class strings, inset-shadow/drop-shadow palette classes  
  Where: frontend/eslint.config.js  
  Why: Review 01-r1 non-blocking; none happen by accident
- [ ] **L2** (from task 01, ~20 lines): Spacing and size tokens as Tailwind theme values, not only CSS variables  
  Where: frontend/src/index.css  
  Why: Review 01-r1 non-blocking
- [ ] **L3** (from task 01, ~3 lines): Pin a non-UTC TZ in the Vitest config so the formatRelative midnight test catches the bug on UTC machines  
  Where: frontend/vite.config.ts or vitest setup  
  Why: Review 01-r2 N1
- [ ] **L4** (from task 01, ~10 lines): Screenshot script: register the signal handler before compose up; SIGTERM exits 143  
  Where: frontend/scripts/screenshots/run.mjs  
  Why: Review 01-r2 N3
- [ ] **L10** (from task 03, ~30 lines): Remove the auth/shell cross-import through navRow; share one ECharts test mock  
  Where: frontend/src/features/auth, features/shell, chart tests  
  Why: Review 03-r1 N5/N6
- [ ] **L11** (from task 00, ~20 lines): Raw text-[13px]-style sizes beside the text-small token (M1-3)  
  Where: frontend/src  
  Why: M1 review optional
- [ ] **L15** (from task 00, ~10 lines): formatRate/formatFraction negative input gives hyphen and unshifted value (M1-7)  
  Where: frontend/src/lib/format.ts  
  Why: M1 review optional
- [ ] **L20** (from task 08, ~40 lines): Screenshot script seeds notifications (rows all, unread, all-read) and captures Login submitting  
  Where: frontend/scripts/screenshots/  
  Why: Review 08-r1: row findings could not be checked visually
- [ ] **L21** (from task 08, ~20 lines): CopyReference: handle clipboard failure, clear timer on unmount; Register empty-password error when the minimum failed to load  
  Where: frontend/src/features/notifications, features/auth  
  Why: Review 08-r1 non-blocking
- [ ] **L31** (from task 13, ~5 lines): Ticket 14 reviewer: confirm PriceChart.tsx (D04 chart) is deleted, and check the backfilling card's range presets still fit  
  Where: frontend/src/features/marketdata  
  Why: Review 13-r1 N1; SY-42 to SY-47 deferred to ticket 14

**Blocked by:** None

**Status:** open

- [ ] A failing test first for each behaviour change, with a mutation check
- [ ] Full `make check` green
