# 01: Register the single account (schema, API, Register screen, D00 tokens)

**Spec:** docs/specs/01-account-access.md (Grill Decisions override the body)
**Plan:** docs/plans/01-account-access/plan.md ("Shared contract for tickets 01–06" is binding)

**What to build:** On a fresh database, `GET /api/v1/auth/registration` says registration is open, and the app shows the Register screen (D01). It has the fields "E-mail or username", "Password" and "Confirm password", shows the password rule up front, and says the app has one account and registration then closes. Submitting creates the `Account` and sends the owner to `/` (still the existing status page until ticket 04). The identifier is stored as entered and compared case-insensitively; the password is stored only as an Argon2id hash. Afterwards registration reports closed, `/register` sends the owner to `/login` (a stub page until ticket 02), and `POST /api/v1/auth/register` returns a 409 problem. This is the first UI ticket, so it also applies the D00 tokens to the frontend theme.

**Blocked by:** None - can start immediately

**Status:** open

- [ ] `identity` domain: `Account` (identifier, normalised identifier, password hash, created-at) with constructor invariants; `PasswordPolicy` (min 12, max 1,024, no composition rules) and identifier rules (3–254 chars, no inner whitespace) per Grill Decisions 1–2. No framework, clock or randomness imports
- [ ] Application: `RegisterAccount` and `GetRegistrationStatus` use cases; outbound ports `AccountRepository` and `PasswordHasher`; the single-account invariant checked through the repository
- [ ] Adapters: `pwdlib` Argon2id `PasswordHasher` (OWASP parameters; add `pwdlib[argon2]`, which the stack PRD names); SQLAlchemy `AccountRepository`; per-request transaction dependency in `app.platform.database`
- [ ] Migration `0002` in `identity`'s own Alembic env: `identity.account` with a unique index on the normalised identifier, and a database-level guarantee of at most one row (for example a unique constant column). A concurrent second insert maps to the same 409
- [ ] HTTP: `public_v1` router in `app_factory` with `getRegistrationStatus` and `registerAccount` (operation IDs as in the shared contract); typed request models; 201 on success; 409 and 422 as RFC 9457 problems. `make codegen` run, and `openapi.json` and the client committed
- [ ] Log event `auth.registered` with the correlation ID, without password, hash or identifier (Grill Decision 14)
- [ ] Frontend: D00 tokens (colours, type scale, tabular numerals) in `src/index.css`; centered auth layout with wordmark; `/register` and a `/login` stub route; the Register form checks only "passwords don't match" client-side (the API enforces the policy and reports it as a 422); redirect away from `/register` once closed. Generated client only; no new npm package
- [ ] Tests, seam 2 (use cases, in-memory fakes): single-account invariant; password policy boundaries (11, 12, 1,024 and 1,025 chars); identifier normalisation (`Owner@Example.com` and `owner@example.com` are the same account)
- [ ] Tests, integration: Argon2id round trip (hash, verify, reject a wrong password; the hash string starts with `$argon2id$`); repository against the Postgres container
- [ ] Tests, seam 1 (HTTP): registration open → register 201 → status closed → second register 409 problem; 422 problem on a short password; the stored row holds no plain-text password
- [ ] Tests, seam 3 (Vitest): Register shows the rule, shows the mismatch error, shows API validation errors, and redirects when registration is closed
- [ ] Doc-writer: glossary entry **Account**; manual page for first-time registration; `code-area-map.md` rows for `app/identity` and `src/features/auth`
