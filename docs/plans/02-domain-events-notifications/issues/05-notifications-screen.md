# 05: Notifications API and screen: list, unread filter, mark read, mark all read

**Spec:** docs/specs/02-domain-events-notifications.md (Grill Decisions override the body)
**Plan:** docs/plans/02-domain-events-notifications/plan.md ("Shared contract for tickets 01–06" is binding)

**What to build:** The Notifications screen (D03) lists notifications newest first, cursor-paginated, with an All / Unread filter. Each item shows a kind icon, title, message, relative time, an unread dot, "Mark as read", the occurrence count when above 1, and a link to the related screen where there is one. "Mark all as read" clears the list's unread state. The endpoints in the shared contract back it, read straight from the read adapter into result types. The Notifications nav item becomes `ready`.

**Blocked by:** 03

**Status:** open

- [ ] Queries `ListNotifications` (keyset cursor on `created_at, id`, `unread` filter, `limit` ≤ `MAX_PAGE_SIZE`) and `UnreadCount`, read by a read adapter into `NotificationView` (no repository import on the query side)
- [ ] Commands `MarkRead` (404 problem for an unknown ID, idempotent) and `MarkAllRead` (one set-based update of unread rows, Grill Decision 14; record it with `backlog_report.py decision`)
- [ ] HTTP on `api_v1` with the operation IDs from the shared contract; typed query and path parameters; `make codegen` committed
- [ ] Frontend `src/features/notifications/`: `NotificationsPage` at `/notifications` (D03 states: mixed list, Unread filter, empty "No notifications", loading skeleton, all read); `kinds.ts` (icon and tone per kind, actionable kinds stand out) and `links.ts` (screen → route; unknown screen → no link); "Load more" pagination; mutations invalidate the list and the unread count; nav item `notifications` set to `ready`
- [ ] Tests, seam 2 (HTTP): pagination across pages without gaps or repeats; `limit` above the maximum → 422 problem; unread filter; mark read then the count drops; mark read twice → 204 both times; unknown ID → 404 problem; mark all read returns the number marked; 401 without a session (spec 01's every-endpoint test picks the routes up)
- [ ] N+1: listing a page of 50 notifications runs a constant number of queries
- [ ] Tests, seam 3 (Vitest): renders each kind, filter switch, mark read, mark all read, empty state, link targets
- [ ] Doc-writer: manual page for the Notifications screen (kinds, filter, nothing is sent outside the app); `code-area-map.md` row for `src/features/notifications` and `app/notifications`
