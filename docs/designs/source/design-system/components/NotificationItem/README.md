# NotificationItem

One row of the Notifications list (and of the Dashboard's latest-3 tile): kind icon, title, message, time, unread dot, mark-as-read, link.

Kind styling (icon tile): actionable kinds (Limit price reached, New plan month) use `primary` on `target-source-subtle` so they stand out; Valuation label changed is neutral; warnings (Price update failed, Provider limit reached) use warning tones; errors (Background task failed after retries, Unexpected error) use error tones and show the technical reference in `mono`.

Unread: `unread` dot in the left gutter, semibold title, "Mark as read" ghost button. Read: no dot, regular title. Time is relative ("2 h ago") with the absolute date in a tooltip.

Consumer provides: kind, title, message, createdAt, read, link target.
