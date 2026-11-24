# 0024. LogIn and ChangePassword delete Sessions in bulk

- **Status:** accepted
- **Date:** 2026-11-24

## Context

The rule "one command changes one aggregate" (CLAUDE.md, ADR 0001) has two exceptions in the `identity` module, both for security.

- `ChangePassword` saves the Account, then deletes every Session of that account except the current one, so a stolen cookie stops working when the owner changes the password.
- `LogIn` deletes the Session presented with the request and purges every Session idle past the timeout, then adds a new Session (a fresh token at every login).

Loading each Session as an aggregate to delete it one by one would be slow and pointless: a Session has no behaviour to protect at that moment. Spec 01, ticket 08 hardened both paths and the question came up in review.

## Decision

`LogIn` and `ChangePassword` may delete Sessions through bulk repository methods (`delete`, `delete_idle_since`, `delete_all_except`), in the same transaction as their main change. This is an accepted exception to "one command changes one aggregate". It applies only to deleting Sessions and only in these two commands.

Reasons: invalidating other Sessions is the point of the security feature; Sessions are short-lived and owned by the Account (referenced by account ID only, no foreign key); deleting them is idempotent, so no invariant spans the Account and its Sessions. `LogIn` verifies the credentials first and deletes only after they pass, so a failed login changes nothing.

## Consequences

- The Account and Session changes commit or roll back together (ADR 0018).
- New commands must not copy this pattern for other aggregates. Any further exception needs its own ADR.
- Tests cover that a password change leaves only the current Session and that a failed login keeps the presented Session.
