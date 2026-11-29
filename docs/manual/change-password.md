# Change your password

You change the password in **Settings**, in the **Account** section (see [App shell](app-shell.md)). It is open at `/settings?section=account`.

## Steps

1. Open **Settings**. The **Account** section is one card with a **Change password** group of fields.
2. Enter your **Current password**.
3. Enter the **New password**. It follows the same rule as at registration: at least 12 characters, at most 1,024, no other rules (see [Register your account](register-account.md)).
4. Enter the new password again in **Confirm new password**.
5. Press **Change password**. The button shows "Changing password…" while it works.

On success a "Password changed" toast appears at the bottom right with "Every other browser is signed out." and a **Close** button, and the three fields are emptied.

## What it does to other browsers

Changing the password **signs you out in every other browser**. Their sessions end at once, and the next thing you do there sends you to Login (see [Log in and log out](log-in-and-out.md)). The browser where you changed the password stays logged in. From then on only the new password logs in; the old one is refused.

## Errors

- **"Passwords don't match."** appears under the confirmation field when the two new passwords differ. Nothing is sent.
- **"Current password is incorrect."** appears under the current-password field. Nothing changes and no session ends.
- A new password that breaks the rule is explained under the **New password** field. Nothing changes and no session ends.
- Any other problem is shown as a message above the button.

An old error disappears when you submit again and the server accepts the change.

## Behind the scenes

- The new password is stored as an Argon2id hash; the password itself is never stored or logged.
- The change is logged as `auth.password_changed`, without any password or hash.
