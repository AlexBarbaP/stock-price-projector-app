# 12 Notifications frontend polish (cleanup)

Leftovers 21, 22, 23 from `python3 scripts/backlog_report.py leftovers 02`.

## Acceptance criteria

- "Mark all as read" is disabled only when the unread count is known to be 0 (not while it loads or after it fails).
- The unread tile's list refreshes with the count (same refetch interval or invalidated together), and both tile queries fetch in parallel.
- The unread badge exposes its label with visually hidden text, not `aria-label` on a `span`, and reads "1 unread notification" at 1.
- Each dashboard tile renders inside an error boundary: a failing tile shows a small error card and the rest of the Dashboard still renders.
- Vitest covers each change. `make check` passes.
