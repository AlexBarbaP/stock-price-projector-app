# 12 Session-expired notice on in-app navigation (fix-forward)

Milestone review cleanup, MUST-FIX (`.backlog/01/reviews/M-cleanup.md`). Spec decision 16 (`docs/specs/01-account-access.md` ~line 150).

## Acceptance criteria

- When the route guard (`frontend/src/features/auth/session.ts`) revalidates a cached session and the server answers 401, it redirects to log-in with `expired: true`, so the "session expired" notice shows (the common case: owner idle, then clicks a menu item).
- A direct visit with no previously cached session still redirects with `expired: false` (no notice).
- Vitest covers both cases.
- `LoginPage.tsx` decides on the HTTP 401 status, not the problem body's `status` (optional finding, same area).
- `make check` passes.
