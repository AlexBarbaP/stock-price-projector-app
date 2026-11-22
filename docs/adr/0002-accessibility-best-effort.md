# 0002. Accessibility is best effort

- **Status:** accepted
- **Date:** 2026-11-22

## Context

The app has one user, runs on the owner's laptop and is used in a desktop browser only. A formal accessibility target (for example WCAG conformance) and an automated gate would cost more than they return here (Q9, architecture PRD non-goals).

## Decision

Accessibility is a best-effort practice, not a target:

- Use semantic HTML.
- Everything reachable and usable by keyboard.
- Every chart has a table alternative.

There is no automated accessibility gate.

## Consequences

- Frontend work follows the three practices above and the reviewer may point out gaps.
- No accessibility tooling in `make check` or `make gate`.
- If the app is ever deployed for other users, revisit this ADR with a supersede.
