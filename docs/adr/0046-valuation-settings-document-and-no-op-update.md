# 0046. Valuation settings: one document row, and a no-change update publishes nothing

- **Status:** accepted (weight range superseded by [ADR 0058](0058-consensus-weights-are-percentages-totalling-100.md))
- **Date:** 2026-11-26

## Context

Spec 08 ticket 09 makes the Valuation settings editable. They hold sections that grow as the model tickets add parameters (trend channel, Monte Carlo, record high, technical). The spec says `ValuationSettingsChanged` is published "on every settings update". Consumers (Withdrawal, the precompute, the label board) recalculate when it arrives.

## Decision

- **One JSONB document row.** `valuation.valuation_settings` holds a single row with `settings_version` and the whole settings as a JSON document, not a column per setting. A new model parameter changes the document, not the schema, and migration `0002` stays additive. Before the first save there is no row and the reader returns the in-code defaults at version 0.
- **Full-document PUT.** `PUT /api/v1/valuation/settings` replaces everything; the aggregate validates the invariants (weights 0 to 1000 with at least one non-Monte-Carlo weight above 0, bounds on parameters, thresholds, period rule) and a failure is a 422 problem.
- **A no-change PUT publishes nothing.** The aggregate reports which sections changed. When none did, the version stays and no event is published. This differs from the spec's wording, and avoids a pointless recalculation by every consumer. A real change raises the version by one and writes the event to the module's outbox in the same transaction.

## Consequences

Consumers can treat each `ValuationSettingsChanged` as a real change; a save that changes nothing is invisible to them. The document is mapped by hand in the store and in the HTTP body, so a new parameter needs edits in both. The update reads then upserts without a version check, so two concurrent saves could both write the same next version; accepted for one user.

> **Note, 2026-11-29:** the "weights 0 to 1000" rule is superseded by [ADR 0058](0058-consensus-weights-are-percentages-totalling-100.md): weights are percentages (0 to 100, 2 dp) that must total exactly 100. The rest of this ADR stands.
