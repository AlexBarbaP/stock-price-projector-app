# 11: Typed history stamp, projector port, owner-today helper, dead restore

**Spec:** docs/specs/13-cleanup-closes-and-guardrails.md (Grill Decisions override the body)
**Plan:** docs/plans/13-cleanup-closes-and-guardrails/plan.md (Contracts are binding)

**What to build:** spec decision 12. A refactor with no behaviour change.

- The price-history stamp becomes a typed value in the withdrawal application layer. The adapter returns data, and the cache-key meaning lives in the application.
- The longevity projector protocol moves to the withdrawal application's outbound ports.
- The owner's-today helper moves to a shared place in the withdrawal application layer. No use case imports it from another use case.
- `LifetimeSnapshot.restore` is removed, because it has no callers.

**Blocked by:** 07, 10

**Status:** open

- [ ] All withdrawal and daily-chain tests pass unchanged, apart from imports
- [ ] import-linter and architecture tests pass
- [ ] No string-built stamp remains in adapters
