# 03: Notification aggregate, raised from events; dead letters become notifications

**Spec:** docs/specs/02-domain-events-notifications.md (Grill Decisions override the body)
**Plan:** docs/plans/02-domain-events-notifications/plan.md ("Shared contract for tickets 01–06" is binding)

**What to build:** The `notifications` module turns events into in-app notifications. A `Notification` (kind, severity, title, message, link, created-at, read-at, source event ID, fingerprint, occurrences) is created by `RaiseNotification`, idempotent per source event ID. The first subscription maps `EventDeadLettered` to a "Background task failed after retries" error notification, so any handler that keeps failing ends as a notification the owner can see. Nothing is sent outside the app.

**Blocked by:** 02

**Status:** open

- [ ] Domain: `Notification` with `NotificationKind` (`event_dead_lettered`, `unexpected_error`), `Severity` (`info`, `warning`, `error`), `NotificationLink` (screen enum plus optional ID); invariants: title and message non-empty and bounded, `read_at` once set is never cleared (`mark_read(now)` is idempotent), occurrences ≥ 1; `record_occurrence(now)` for ticket 04
- [ ] Application: `RaiseNotification` command (no-op when a notification with that source event ID exists); `NotificationRepository` port
- [ ] Migration `0003` in `notifications`: `notification` table with indexes on `created_at, id` (list order), a partial index on unread rows, a unique index on `source_event_id` where set, and an index on `fingerprint, created_at` (used by ticket 04)
- [ ] `adapters/inbound/events.py` `subscriptions()` with the `EventDeadLettered` handler; message names the publisher module and event type, the link is empty, the reference shown is the dead event ID's short form
- [ ] No outbound adapter other than the database; no e-mail, push or HTTP client; titles and messages are never logged
- [ ] Tests, unit: read-at never cleared; idempotent mark read; raise twice with the same source event ID → one notification
- [ ] Tests, seam 1 (real Postgres): a throwaway publisher's always-failing handler → after 5 `run_once()` rounds with the clock moved past each backoff, exactly one `event_dead_lettered` notification exists; delivering the same `EventDeadLettered` twice still gives one
- [ ] Doc-writer: glossary entry **Notification**; context map: every module → `notifications` via `EventDeadLettered`
