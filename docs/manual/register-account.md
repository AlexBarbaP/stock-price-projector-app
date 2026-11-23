# Register your account

The app has one account, for you. You create it the first time you open the app. After that, registration closes for good.

## First-time registration

1. Open the app on a fresh install. It shows the **Create your account** screen. (Any address redirects you there while no account exists.)
2. Fill in:
   - **E-mail or username**: 3 to 254 characters, no spaces. Use whatever you will remember; it does not have to be an e-mail address. Capitals are kept as you type them, but sign-in ignores them, so `Owner@Example.com` and `owner@example.com` are the same.
   - **Password**: at least 12 characters, at most 1,024. There are no other rules (no required digits or symbols). A long passphrase works well.
   - **Confirm password**: type the password again.
3. Submit. The account is created and you land on the home page.

The screen states the password rule and says that the app has one account and registration then closes.

## What you may see

- **Passwords don't match**: shown on the form before anything is sent.
- **Password or identifier rejected**: the server checks the rules and shows its message next to the field (too short, too long, spaces in the identifier). Fix it and submit again.

## After registering

- Registration is closed. Opening `/register` sends you to the sign-in page (a placeholder until sign-in arrives).
- Trying to register a second account is refused with a "conflict" error. There is no way to add another account.
- Only a hash of your password is stored (Argon2id), never the password. The identifier and password are not written to the logs.
