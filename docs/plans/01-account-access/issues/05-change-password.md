# 05: Change password from Settings, ending other sessions

**Spec:** docs/specs/01-account-access.md (Grill Decisions override the body)
**Plan:** docs/plans/01-account-access/plan.md ("Shared contract for tickets 01–06" is binding)

**What to build:** In Settings → Account the owner enters the current password, a new password and its confirmation. `PUT /api/v1/auth/password` verifies the current password (a 400 problem "Current password is incorrect." otherwise) and checks the policy (422). It then stores the new Argon2id hash and deletes every other session of the account; the current session stays signed in. The screen shows the saved toast or the error.

**Blocked by:** 04

**Status:** open

- [ ] `Account.change_password(new_hash)` method (no setter) and the `ChangePassword` use case: verify the current password, apply `PasswordPolicy`, replace the hash, and delete other sessions through `SessionRepository.delete_all_except(account_id, current)`. The command changes the `Account`; deleting the sessions is the repository's set-based cleanup (record this with `backlog_report.py decision`)
- [ ] HTTP `changePassword` on `api_v1` (typed request: current, new); 204, 400 and 422 problems; `make codegen` committed
- [ ] Log event `auth.password_changed`; no password or hash logged
- [ ] Frontend: `AccountSection` registered as the `account` settings section, with fields per D02 (current, new, confirm), a client-side mismatch check only, the saved toast, and API errors shown inline
- [ ] Tests, seam 2: a wrong current password is refused; the policy applies to the new password; other sessions are removed and the current one kept
- [ ] Tests, seam 1 (HTTP): with two logged-in clients, changing the password in one gives the other a 401 while the first still works; the old password no longer logs in and the new one does; 400 and 422 problem bodies; the stored hash is Argon2id and differs from the old one
- [ ] Tests, seam 3 (Vitest): the section renders in Settings; mismatch error; success toast; the 400 error is shown
- [ ] Doc-writer: manual: changing the password, and that it signs out other browsers
