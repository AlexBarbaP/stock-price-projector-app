---
id: "D01"
title: Login and Register screens
kind: design
depends_on: ["D00"]
blocks: ["01"]
source_specs: ["01"]
prd_refs: [F1, F3, F4, F33, F34]
---
# D01 — Login and Register screens

> Design spec. Designed with Claude as a claude.ai Design artifact on the D00 design system, then validated by the owner. Status lives in docs/BACKLOG.md.

## Screens and content (from spec 01)

- **Register (first visit only):** creates the single account. Fields: e-mail or username, password, confirm password. Password rules shown up front. After success the owner goes to the Dashboard. Once an account exists, the screen is never offered again.
- **Login:** username/e-mail and password. Inline error for wrong credentials, without saying which field is wrong. After login the owner returns to the page they were on (expired session) or to the Dashboard.
- **Session expired:** after 30 minutes idle the owner lands on Login with a short notice ("Your session expired. Log in again to continue."), keeping the return path.

## States

Empty form, field validation errors, wrong credentials, submitting, session-expired notice.

## Design prompt

> Using the D00 design system, design the **Register** and **Login** screens of a single-user, desktop-only ETF sell-planning app. Use the centered auth layout with a small wordmark.
>
> **Register** is shown only on the very first visit, to create the one and only account: fields "E-mail or username", "Password" and "Confirm password", with the password rules visible under the field, and a primary "Create account" button. Add a one-line explanation that this app has a single account and registration closes afterwards.
>
> **Login**: "E-mail or username", "Password", "Log in" button. There's no "sign up" link and no "forgot password" (single local user).
>
> Show these states as separate frames: empty Register; Register with validation errors (passwords don't match, too short); empty Login; Login with a "Wrong username or password" error that doesn't say which field is wrong; Login while submitting; Login showing a "Your session expired. Log in again to continue." notice.

## Validation checklist (owner)

- [ ] Register makes clear this is a one-time, single-account setup.
- [ ] Errors are clear and the wrong-credentials message doesn't leak which field is wrong.
- [ ] The session-expired state is visible but calm.

## Out of scope

Second factor, lockout messages and recovery codes (spec 99).

## Design artifact

- Link: https://claude.ai/artifact/GoxhrHfTZJDHmxBZqKdvKX
- Approved on: 2026-11-22
