# 08: Login, Register and Notifications rebuilt

**Spec:** docs/specs/14-design-conformance.md (Grill Decisions override the body)
**Plan:** docs/plans/14-design-conformance/plan.md (Contracts and the dropped-findings list are binding)

**What to build:** Login, Register and Notifications per their designs and stories 43 to 55.

Behaviour fixes, each with a failing test first: Register reports a too-short password and a mismatch at once on the client (minimum from the API, ticket 04); an empty Register form shows an error on every empty field in the design's wording; inputs disabled and the button busy while sending; "Mark all as read" disabled while the unread count loads.

**Audit:** all of `audit/03-login-register.md` (LR-01 to LR-34V) and `audit/04-notifications.md` (NT-01 to NT-39V; NT-25 dropped for "Price update failed, using stored data"; the page-count and range parts of Pagination dropped by G8). Undrawn: Login session expired, Notifications empty and loading.

**Blocked by:** 03, 04

**Status:** open

- [ ] Every finding ID listed above is applied or, if dropped, left as the plan says; the reviewer checks them against `docs/designs/images/` with the screenshot script
- [ ] Undrawn states built from design-system patterns, each recorded with `python3 scripts/backlog_report.py decision` (W15)
- [ ] Feature code uses only shared components, tokens and `lib/format.ts`; no derived value computed in the frontend (A11)
- [ ] Page tests (Vitest + Testing Library, mocked generated client) assert structure, copy and each state (filled, empty, loading, error, stale where drawn); e2e journeys updated to new labels and roles
- [ ] Doc-writer: manual pages and screenshots for these screens and `code-area-map.md` updated
