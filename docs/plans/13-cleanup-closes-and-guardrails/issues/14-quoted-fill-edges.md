# Quoted-close fill: unfillable Symbols and splits on unpriced days

**Spec:** docs/specs/13-cleanup-closes-and-guardrails.md (Grill Decisions override the body)
**Plan:** docs/plans/13-cleanup-closes-and-guardrails/plan.md (Contracts are binding)

**What to build:** follow-up to 13-05 from its review (.backlog/13/reviews/05-r1.md F1–F3). The spec requires "Running it again changes nothing" for the start-up re-fetch; today a Symbol that can never be filled (a stored day the provider no longer returns, or a delisted Symbol) is re-fetched at every start, publishes `PricesUpdated` each time, or turns a `complete` Symbol `failed` with a warning notification. Make the fill remember an attempt that could not fill some days (for example, mark those days or the Symbol as attempted for this provider response) so a later start does nothing for them, while a genuinely new gap is still filled. Also: build the split factors from the chart's split events regardless of whether that day has a price, so a split on an unpriced day (or after the last priced day) still undoes correctly; and add a daily-run test showing a new day gets its Quoted close.

**Blocked by:** 05

**Status:** open

- [ ] A Symbol whose stored days include one the provider no longer returns is fetched at most once; a second start sends no provider call, publishes no event, and leaves the Symbol `complete` with no new notification
- [ ] A delisted Symbol (provider returns nothing) does not turn `failed` again at every start
- [ ] A split dated on a day with no price, and one after the last priced day, still give correct Quoted closes for every earlier day
- [ ] The daily price job stores a Quoted close for each new day (test)
- [ ] Any additive schema change stays in marketdata's own Alembic environment
