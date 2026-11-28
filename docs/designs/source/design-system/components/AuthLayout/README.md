# AuthLayout

Centred layout for Login and Register: small wordmark above a 400px card (`auth-panel-width`, `radius-xl`) on `background`. No sidebar.

Rules: one column of fields, full-width primary button; form-level messages (session expired = `info`, wrong credentials = `error` "Wrong username or password", never naming the field) sit above the fields as an InlineWarning. Register adds the password rules under the Password field and a one-line note that this app has a single account and registration closes afterwards. No sign-up or forgot-password links.

The spec mentions a two-panel login layout; the owner's D01 prompt asks for the simple centred one, so the centred layout is the standard. A second (illustrative) panel could be added at ≥1440px without changing the card.

Consumer provides: title, form, optional notice.
