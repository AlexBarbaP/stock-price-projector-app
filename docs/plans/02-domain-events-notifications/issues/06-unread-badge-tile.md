# 06: Unread count in the navigation and the Dashboard tile

**Spec:** docs/specs/02-domain-events-notifications.md (Grill Decisions override the body)
**Plan:** docs/plans/02-domain-events-notifications/plan.md ("Shared contract for tickets 01–06" is binding)

**What to build:** The Notifications nav item shows an unread badge from `getUnreadNotificationCount`. It refetches on window focus, every 60 seconds, and after any mark-read (Grill Decision 15). The Dashboard gets the "Unread notifications" tile (D02): the count plus the three latest notifications, each linking like the list, and a link to the Notifications screen. The tile has an empty state.

**Blocked by:** 05

**Status:** open

- [ ] `UnreadBadge` in the shell nav item for `notifications` (hidden at 0; "99+" above 99; readable text, not colour alone)
- [ ] `UnreadNotificationsTile` registered in `dashboardTiles` as `unread-notifications` (order 50), using `getUnreadNotificationCount` and `listNotifications` with `limit=3`; loading skeleton and empty state
- [ ] One shared query key for the count so the badge, tile and screen stay in sync
- [ ] Tests, seam 3 (Vitest): badge hidden at 0, shown with the count, capped at 99+; the tile shows the count and three latest; marking read on the screen updates the badge (invalidation)
- [ ] Doc-writer: manual: the badge and the Dashboard tile
