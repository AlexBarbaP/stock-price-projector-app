# 02: Architecture tests

**Spec:** docs/specs/00b-quality-gates.md (Implementation Decisions: Architecture tests)

**What to build:** Machine-checked design rules so agents can't erode the hexagonal modules, pure domain, per-module schemas, shared-kernel allowlist or decimal money.

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] import-linter contracts: per-module layers; pure domain + shared kernel forbidden imports; modules only import each other via `application.api`
- [ ] pytest checks: no cross-schema references; shared-kernel allowlist; no float in money types; CQRS-lite and no public setters where feasible
- [ ] Each rule is its own test and fails on a planted violation in a test-only fixture
- [ ] Runs as part of the backend test suite on the real tree, green
