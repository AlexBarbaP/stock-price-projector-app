# Log in and log out

The app asks you to log in before it shows anything. There is one account, made on the [Register](register-account.md) screen.

## Logging in

1. Open the app. If you are not logged in, you see the **Login** screen at `/login`. (While no account exists, it sends you to Register instead.)
2. Enter your **e-mail or username** and your **password**. Capitals in the identifier do not matter.
3. Submit. The button shows a spinner and "Logging in…", and the fields are disabled while it works. You land on the page you were trying to reach, or on the home page.

The screen is a single 400 px card under the app wordmark, with the line "Single-user app running on this computer." below it (the same layout as Register).

If the identifier or the password is wrong, a red alert titled **Wrong username or password** appears under the heading. It does not say which one was wrong. Nothing else changes: if you were already logged in, you stay logged in. Any other failure (for example the server is unreachable) shows a red alert, "Something went wrong. Try again."

Every login starts a new session. A session you already had in that browser is ended.

## Staying logged in

The app logs you out after **30 minutes without activity**. Each time you use the app the clock starts again, so you are not logged out while you work. Closing the tab does not log you out; the session stays valid until the 30 minutes pass or you log out.

The app re-checks your session with the server when you move to another page, at most every 30 seconds. Only a refusal with HTTP status 401 counts as an expiry; a server error does not log you out.

When the session has expired, the next thing you do sends you to the Login screen with a blue information alert, "Your session expired. Log in again to continue." After you log in you return to the page you were on.

## Every page needs a session

Every page except **Login** and **Register** requires a live session. If you open any other address while logged out, you go to Login, and after logging in you return to that page. Behind the pages, every part of the app's interface refuses requests without a session in the same way.

If your session ends while you use the app (the 30 minutes ran out), the next action sends you to Login with that notice (a blue information alert under the heading). That notice means the session ended, not that anything was lost. A plain visit without a session, or a wrong password, shows no notice.

## Logging out

Use **Log out** in the app menu (see [App shell](app-shell.md)). The session ends at once, and the old browser cookie no longer works.

## Behind the scenes

- The browser keeps only a random token in a cookie that scripts and other sites cannot read or send. The server stores a one-way hash of it, so a copy of the database cannot be used to log in.
- Login, failed login, logout and expiry are logged without your password, identifier or token. See [ADR 0019](../adr/0019-server-side-sessions.md) and [ADR 0020](../adr/0020-endpoints-are-protected-by-default.md).
