# 03: Consensus and target-source resolution

**Spec:** docs/specs/08-valuation-projections.md (Grill Decisions override the body)
**Plan:** docs/plans/08-valuation-projections/plan.md ("Shared contract for the model tickets" is binding)

**What to build:** `consensus` and `resolve_target_source` in `app.valuation.domain`, with `ModelWeights`, `TargetSource` (`Consensus` / `DefaultModel`), `ConsensusResult`, `TargetSourceResult` and `TargetSourceNotice`, by Grill Decision 13 and the shared contract.

**Blocked by:** 01

**Status:** open

- [ ] Equal weights; trend (90 / 100 / 110, score 50), Monte Carlo (80 / 100 / 120, no score), record high (no value), technical (95 / 100 / 105, score −10): consensus low 88.3333, fair 100, high 111.6667, score 20, label on price; `models_used` excludes record high
- [ ] Weights trend 2, Monte Carlo 1, technical 1 on the same results: low 88.75, high 111.25, score 30 (Monte Carlo never counts in the score)
- [ ] No model with a value, or every remaining weight 0 → consensus without targets and score
- [ ] `DefaultModel(TECHNICAL)` without targets (long window) but with a score: targets from the consensus with notice `TARGETS_FROM_CONSENSUS`, its own score
- [ ] `DefaultModel(MONTE_CARLO)`: its targets, the consensus score, notice `SCORE_FROM_CONSENSUS`
- [ ] Score rounded half-even to an integer before the label: 33.5 → 34 overpriced; 32.5 → 32 on price; −33.5 → −34 underpriced
- [ ] Hypothesis: with equal positive weights every consensus target lies between the lowest and highest model value; low ≤ fair ≤ high; score within range
- [ ] A negative weight is rejected by `ModelWeights`
