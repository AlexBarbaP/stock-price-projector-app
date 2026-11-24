# 0026. MarkAllRead updates all unread Notifications in one statement

- **Status:** accepted
- **Date:** 2026-11-24

## Context

The rule "one command changes one aggregate" (CLAUDE.md, ADR 0001) has an exception in the `notifications` module. The Notifications screen offers "Mark all as read" (spec 02, Grill Decision 14). Loading every unread Notification as an aggregate to set `read_at` one by one would cost a query per row and gain nothing: marking read has no invariant that spans Notifications. ADR 0024 set the precedent for a bulk repository method in one named command.

## Decision

`MarkAllRead` may call one set-based repository method that runs `UPDATE ... SET read_at = now WHERE read_at IS NULL` and returns the number of rows changed. The `WHERE read_at IS NULL` guard keeps the glossary rule that `read_at` is set once and never cleared. The command goes through the repository port (not the read adapter), in the request transaction (ADR 0018). The exception covers only this command; `MarkRead` still loads and saves one aggregate.

## Consequences

- Marking all read is one statement however many rows exist, and repeating it changes nothing (it returns 0).
- Other commands must not copy this pattern; any further exception needs its own ADR.
- Tests cover that the response carries the number marked and that the unread count falls to 0.
