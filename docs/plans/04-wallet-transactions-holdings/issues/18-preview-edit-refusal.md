# 18 Preview of an edit gives the edit's refusal (cleanup fix-forward)

From milestone review `.backlog/04/reviews/Mcleanup.md` N4.

## Acceptance criteria

- Previewing an edit that changes the Symbol (to any Symbol, tracked or not) or the type returns the same refusal (status, detail and field errors) as `EditTransaction` would: the changed type/Symbol check runs before the tracked-Symbol check in `PreviewTransaction`.
- An API test covers the untracked-Symbol case for both preview and edit and asserts identical problem bodies.
- `make check` green.
