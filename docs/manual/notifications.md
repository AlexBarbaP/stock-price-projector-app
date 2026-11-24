# Notifications

The **Notifications** screen (menu: Notifications) lists the messages the app raises for you. Nothing is sent outside the app: no e-mail, no push. You only see a message here when you open the screen.

## The list

Notifications are listed newest first. Each one shows:

- **An icon** for its kind. Kinds that need your attention (the two below) are drawn in red, and an unread one has a red outline.
  - **Background task failed**: a background step gave up after retrying. It has no link; the title and message say what failed.
  - **Unexpected error**: the app hit a fault it did not expect. The message holds a reference ID you can quote when reporting it.
  - Any other kind shows a plain bell icon.
- **A blue dot** and a bold title while the notification is unread. A read one has no dot and a normal-weight title.
- **A count such as "3 times"** when the same fault happened again within an hour. Repeats of one fault add to this count instead of adding new rows.
- **The message** and **how long ago** it was raised.
- **Open**, a link to the related screen (for example the Wallet or Settings), when there is one. A notification with no related screen, or one whose screen is not built yet, shows no link.
- **Mark as read**, on unread notifications only.

## Filter, counts and paging

- **All / Unread** switches the list. The Unread tab shows how many unread notifications exist, such as "Unread (4)". That number counts every unread notification, not only the ones loaded.
- The list loads in pages. When more exist, **Load more** appears below it; it fetches the next, older page.
- **Mark as read** marks one notification read. The list and the Unread count update at once. Marking one already read changes nothing. Under Unread, the notification leaves the list.
- **Mark all as read** (top right) marks every unread notification read, including ones on pages you have not loaded. It is disabled when there is nothing unread, and stays usable while the unread count is still loading.

## Unread badge and Dashboard tile

- The **Notifications** menu item shows a badge with the unread count. It is hidden at 0 and reads "99+" above 99. Screen readers hear it as, for example, "1 unread notification". It refreshes when you return to the window and every 60 seconds, and updates at once after Mark as read or Mark all as read.
- The Dashboard has an **Unread notifications** tile: the count, the latest three unread (linked to their screens when they have one) and an **All notifications** link. See [App shell](app-shell.md).

## Empty and loading states

- While the list loads you see grey placeholder rows.
- With no notifications, the screen says **No notifications**.
- Under Unread with everything read, the same "No notifications" message shows; the Unread count reads (0) and Mark all as read is disabled.
- If the list cannot be loaded, an error line says "Could not load notifications."

Marking a notification read never deletes it: switch back to All to see it.
