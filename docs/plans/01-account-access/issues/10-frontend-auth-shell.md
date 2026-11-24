# 10 Frontend auth and shell fixes (cleanup)

Leftovers 8, 9, 11, 14, 15, 17, 20 from `python3 scripts/backlog_report.py leftovers 01`.

## Acceptance criteria

- `isUnauthorized` decides on the HTTP status, not the problem body's `status`; a non-problem 401 redirects to log-in.
- Log-out with an expired session settles in one navigation (no race between the 401 redirect and the log-out redirect).
- The exported router does not rely on a `queryClient: undefined!` context; it is safe to use outside `App`.
- One route-path union is shared by the nav registry and the router.
- `SettingsPage` renders a sensible empty state when the section registry is empty.
- `AccountSection` clears a stale API error when the client-side mismatch error appears.
- The route guard does not trust a cached session forever: set a `staleTime` or revalidate on navigation.
- Vitest covers each change. No business logic in the frontend; generated client only. `make check` passes.
