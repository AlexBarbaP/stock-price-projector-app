# 13: Positive limit-price frame, snapshot polling, baseline captions

**Spec:** docs/specs/13-cleanup-closes-and-guardrails.md (Grill Decisions override the body)
**Plan:** docs/plans/13-cleanup-closes-and-guardrails/plan.md (Contracts are binding)

**What to build:** spec decisions 15 to 17.

- **Notifications.**
  - A notification kind gets a frame tone as well as an icon tone.
  - While unread, the limit-price kind has a positive (green) frame, error kinds keep the red frame, and other kinds keep the plain card.
- **Snapshot refresh.**
  - After a sale, the lifetime-snapshot list is polled about once a second until the newest snapshot differs from the one before the sale, for at most 10 s.
  - Polling stops on unmount. This replaces the fixed 2 s follow-up.
- **Baseline tables.** Each per-year table has a visible `<caption>` with the year, instead of `aria-label`.

**Blocked by:** 01

**Status:** open

- [ ] Page test: the limit-price notification, unread, has the positive frame and not the red one. An error kind is red.
- [ ] Page test with fake timers: polling stops when a new snapshot appears, stops after 10 s without one, and stops on unmount
- [ ] Page test: tables are found by their caption
- [ ] Doc-writer: manual notifications and withdrawal pages updated if they describe these
