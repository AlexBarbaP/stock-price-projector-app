# 11 Dashboard tile data signal (cleanup)

Leftover 12 from `python3 scripts/backlog_report.py leftovers 01`; ADR 0021 (registries). Needed before spec 02 task 06 adds the first real tile (unread badge).

## Acceptance criteria

- The dashboard tile contract (`frontend/src/features/dashboard/tiles.ts`) lets each tile report whether it has data.
- The first-run empty state shows when no registered tile has data, and is hidden once any tile has data.
- Vitest covers both states. ADR 0021 updated if the contract changes. `make check` passes.
