# 05 Performance frontend tidy (cleanup)

Leftovers from `.backlog/06/leftovers.jsonl` (n = line number). Read each item there for its full text.

## Acceptance criteria

- n7: the Performance badge, and the Holdings badge, show Stale only when a refresh failed for a Symbol held today, not one already sold. Add a test.
- n5: the missing-prices sentence uses "it" for one Symbol and "they" for several. `PerformanceChart` and `PriceChart` share their echarts setup and cleanup through one helper, with no change in behaviour.
- `make check` green. The frontend holds no business logic. Deciding whether a Symbol is "held today" must come from the API's holdings rows, not from client-side maths.
