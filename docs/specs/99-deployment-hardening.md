---
id: "99"
title: Deployment hardening
depends_on: ["01"]
prd_refs: [H1, H2, H3, H4, H5, F3, F34]
modules: [identity]
---
# 99 — Deployment hardening

> Draft synthesised from the PRDs. Not grilled yet (W2). Status and readiness live in docs/BACKLOG.md. **Parked:** not scheduled. Required only before the app is reachable from anywhere but the owner's laptop.

## Problem Statement

The app's security is sized for one user on `localhost` (Architecture PRD, Security "Now"). Once it's reachable from a network, a single password, no lockout, idle-only session expiry, no Content Security Policy and plain HTTP would expose the owner's full wallet history. The Architecture PRD makes H1–H5 a checklist that must be complete before any deployment. The success measure is no deployment with any item missing.

## Solution

Harden the app before it's deployed:

- **H1:** a TOTP second factor with one-time recovery codes, stored hashed.
- **H2:** lockout with a growing delay after 5 failed logins.
- **H3:** a 12 h absolute session timeout, and the session ID rotated at login.
- **H4:** a strict Content Security Policy without `unsafe-inline`, plus the standard security headers, verified by a test.
- **H5:** TLS 1.2 or later everywhere with HSTS, and the database and backups encrypted at rest.

The same spec decides the deployment target (Tailscale or a public host) and revisits phone layouts (F34).

## User Stories

1. As the owner, I want to enrol a TOTP authenticator app, so that a stolen password alone can't open my wallet.
2. As the owner, I want a QR code and a manual key at enrolment, so that I can add the account to my authenticator.
3. As the owner, I want to confirm enrolment with a valid code before it's switched on, so that I can't lock myself out by mistake.
4. As the owner, I want to be asked for a TOTP code after my password at every login, so that both factors are always checked.
5. As the owner, I want one-time recovery codes shown once at enrolment, so that I can still log in if I lose my phone.
6. As the owner, I want recovery codes stored hashed and each usable only once, so that a database leak doesn't reveal them.
7. As the owner, I want to regenerate recovery codes, which invalidates the old ones, so that I can replace a set I've used or exposed.
8. As the owner, I want repeated failed logins to be slowed down with a growing delay after 5 failures, so that guessing my password is impractical.
9. As the owner, I want failed TOTP codes to count toward the lockout, so that the second factor can't be brute-forced.
10. As the owner, I want a clear message when I'm locked out and for how long, so that I know when to try again.
11. As the owner, I want every session to end after 12 hours regardless of activity, so that a forgotten session doesn't stay open.
12. As the owner, I want the session ID rotated at login, so that session fixation isn't possible.
13. As the owner, I want a strict Content Security Policy without `unsafe-inline`, so that injected scripts can't run.
14. As the owner, I want the standard security headers set on every response, so that common browser attacks are blocked.
15. As the owner, I want a test that fails if the CSP or a header is missing or weakened, so that a later change can't silently remove them.
16. As the owner, I want all traffic over TLS 1.2 or later with HSTS, so that nobody on the network can read or alter it.
17. As the owner, I want the database and the backups encrypted at rest on the server, so that a stolen disk or backup doesn't reveal my data.
18. As the owner, I want a deployment checklist that confirms H1–H5 before go-live, so that the app is never deployed half-hardened.
19. As the owner, I want phone layouts reconsidered when the app is deployed, so that I can check the plan away from my desk if I decide I need to.

## Implementation Decisions

- **Module:** `identity` owns TOTP enrolment, recovery codes, lockout state and the session timeouts. Headers and CSP are an inbound-adapter concern (HTTP middleware). TLS and at-rest encryption belong to the deployment setup, not the domain.
- **Domain (A3):**
  - The account aggregate gains a second-factor state (not enrolled, pending, enrolled) and a hashed recovery-code set.
  - A login-attempt policy computes the delay from the failure count (pure, with the Clock port).
  - The session aggregate gains `created_at`, with an absolute expiry of 12 h on top of the 30 min idle expiry.
- **TOTP:** the RFC 6238 secret is stored encrypted with a key from `.env`, never logged (A14). Recovery codes are hashed with Argon2id, like passwords (S1).
- **Session rotation:** a new session ID is issued on successful login (after the second factor), and the old one is invalidated.
- **Headers:** CSP with no `unsafe-inline` (this may need nonces, or no inline styles from the UI libraries; to check in the grill), `X-Content-Type-Options`, `Referrer-Policy`, `frame-ancestors 'none'` and `Permissions-Policy`. HSTS is set once TLS is on.
- **Schema:** additive migrations in `identity`'s schema for second-factor data, recovery codes and login attempts.
- **API (`/api/v1`):**
  - TOTP enrol, confirm and disable;
  - recovery-code regenerate;
  - the login flow gains a second-factor step;
  - lockout returns a problem detail with retry-after.
- **Screens:** a TOTP step on Login, and second-factor enrolment and recovery codes in Settings.
- **Deployment:** TLS termination and HSTS at the chosen host or reverse proxy. Encrypted database volume and backups on the server. Compose and the 12-factor config from the stack PRD carry over unchanged.
- **New dependencies** (a TOTP library, a reverse proxy) aren't named in the stack PRD, so they are a hard stop (W14) unless decided in the grill.

## Testing Decisions

- **Seam 1 (proposed — confirm in grill):** the auth API with a real database. Login with password + TOTP; wrong code; recovery code used once then rejected; lockout delay growing after 5 failures; session rejected after 12 h (fake clock); session ID changed after login.
- **Seam 2 (proposed — confirm in grill):** a headers test over every route, asserting CSP (no `unsafe-inline`) and each standard header (H4).
- **Unit:** the lockout policy and session expiry with a fake clock and hand-worked delays. TOTP verification against RFC 6238 test vectors.
- **E2E:** journey 1 (from spec 01) is extended with TOTP enrolment and login.
- **Deployment check:** a scripted check of the deployed host for TLS version, HSTS and headers, run before go-live.

## Acceptance Criteria

- [ ] TOTP enrolment with confirmation. Login requires password + TOTP. Recovery codes are hashed and single use (H1).
- [ ] A growing delay applies after 5 failed logins, counting TOTP failures (H2).
- [ ] Sessions expire after 12 h absolute or 30 min idle. The session ID rotates at login (H3).
- [ ] Strict CSP without `unsafe-inline` and the standard headers are present on every response, verified by a test (H4).
- [ ] TLS 1.2+ with HSTS everywhere. Database and backups are encrypted at rest (H5).
- [ ] A deployment checklist confirms H1–H5 before the app is reachable from a network.
- [ ] The user manual covers enrolment, recovery and lockout.

## Out of Scope

- The localhost security baseline (S1–S3): spec 01.
- Several users, roles or public sign-up: never (Non-goals).
- Production-grade verification (OWASP ASVS mapping, fuzzing, load tests): Architecture PRD non-goals.

## Open Questions for the Grill

1. **Deployment target: Tailscale or a public host with TLS (stack PRD open question)?** *Recommendation:* Tailscale. The app is only for the owner, so a private network removes public exposure. TLS comes from Tailscale's HTTPS certificates. H1–H5 still apply.
2. **Phone layouts (F34)?** *Recommendation:* revisit at deployment time. If the owner wants phone access, start with responsive Dashboard and Withdrawal plan screens only, as a separate spec.
3. **Lockout delay curve.** *Recommendation:* after 5 failures, delay 2^(n−5) seconds, capped at 15 minutes, and reset on a successful login.
4. **CSP and the UI libraries.** Does shadcn/ui or ECharts need inline styles? *Recommendation:* use a nonce-based `style-src` if needed. Record the decision in an ADR.
5. **TOTP library and reverse proxy.** *Recommendation:* `pyotp` for TOTP, and Caddy if a public host is chosen. Both need the owner's approval (W14).

## Further Notes

- This spec stays **parked** in the backlog until the owner decides to deploy. Deploying is the owner's decision, never an agent's (Agentic Workflow PRD, Risks).
