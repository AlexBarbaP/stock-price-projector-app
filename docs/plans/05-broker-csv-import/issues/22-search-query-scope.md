# Symbol search query takes no repository or publisher

**Spec:** docs/specs/05-broker-csv-import.md (Grill Decisions override the body)
**Plan:** docs/plans/05-broker-csv-import/plan.md

**What to build:** fix-forward from the cleanup milestone review (.backlog/05/reviews/Mcleanup.md, must-fix). `SearchSymbols` sits on the query side, yet its `SymbolUnits` scope hands it a `SymbolRepository` and an `EventPublisher`, breaking the CLAUDE.md rule "queries read projections into result types; commands load aggregates through repositories" (the architecture test only checks imported names). Give the search query a scope (or port) that exposes only the read it needs (the tracked symbols), keeping the provider call outside any open transaction (ADR 0027 update of 2026-11-28). The add-symbol command keeps its own scope.

Docs (doc-writer, after review): fix docs/manual/symbols.md line ~61 (name searches do run the same-name rule where applicable; check the code), the ADR 0042 update title if it says "ticker query" wrongly, and the two wrong lines in docs/manual/import.md (~41, ~43) named in the milestone review.

**Blocked by:** —

**Status:** open

- [ ] The search query's scope exposes no repository and no event publisher; a test (or an architecture rule extension, if cheap) proves the query side cannot reach them
- [ ] Provider still called with no transaction or connection held (existing probe test passes)
- [ ] Existing search tests pass unchanged
