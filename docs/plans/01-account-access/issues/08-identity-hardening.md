# 08 Identity backend hardening (cleanup)

Leftovers 1, 2, 5, 6, 7, 16, 18, 19, 21, 22, 24 from `python3 scripts/backlog_report.py leftovers 01`. Reviews in `.backlog/01/reviews/`.

## Acceptance criteria

- Argon2id hash and verify run off the event loop (`asyncio.to_thread` or equivalent) in the outbound password hasher.
- The identity HTTP adapter gets the hasher from `app.state` wiring like the clock and ID generator, not a module-level global.
- `Settings.session_idle_timeout_seconds` defaults from the domain `IDLE_TIMEOUT`, so the two cannot drift.
- The `Session` constructor rejects naive datetimes with the domain's `InvalidValueError` before comparing them.
- `LogIn` verifies credentials before it deletes the presented session or purges sessions; a failed login changes nothing even without a rollback (test it).
- `AccountRepository.save` writes every changeable column (or is renamed to what it does).
- `changePassword` uses the session token `require_session` already verified; no empty-string fallback.
- Registering when an account already exists returns 409 even with invalid input (check existence first).
- 401 responses carry a `WWW-Authenticate` header (RFC 9110); `openapi.json` regenerated if it changes.
- Loading a stored account does not re-run identifier input rules (reconstitution path separate from creation).
- Each behaviour change has a test. Glossary terms as written. `make check` passes.
- Doc step: an ADR recording that `LogIn` and `ChangePassword` delete Sessions in bulk as an accepted exception to one command, one aggregate (leftover 19).
