# 07 ADR 0019 update note

Milestone review M1-1 (`.backlog/01/reviews/M1.md`): ADR 0019 still tells later endpoints to *return* a 401 instead of raising it ("Any endpoint that rejects an expired session must do the same", "must keep the return-not-raise rule"). ADR 0020 replaced that: `require_session` checks in its own committed transaction and raises.

## Acceptance criteria

- `docs/adr/0019-server-side-sessions.md` gets a dated update note (2026-11-23) saying the return-not-raise rule is superseded by ADR 0020, with a link; the two sentences are marked superseded, not deleted.
- No code changes. `make check` passes.
