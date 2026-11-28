# FormField

shadcn `Form` + `Label` + `Input` / `Switch` / `RadioGroup` with react-hook-form; label above, helper or error below.

States: default, focus (2px `ring`), invalid (`destructive` border + error line with icon and `status-error-text`), disabled / read-only (server-computed values like Amount sit on `muted`).

Rules:
- Labels in sentence case, above the field. Number inputs right-align and show the unit as a prefix adornment (`€`), never inside the value.
- Input accepts Dutch decimals (`98,40`); the inbound request model on the server validates. The UI does not compute derived values: "Amount" is a read-only preview the server returns.
- Error text says what to do: "You hold 40 shares; you can't sell 55.", "Passwords don't match.", "Use at least 12 characters." Wrong credentials go in a form-level InlineWarning, not under a field.
- Radio choices with explanations use bordered option cards (selected = `primary` border on `target-source-subtle`).
- Switch for on/off settings, with the state written next to it.

Consumer provides: label, control, optional help text, error message from validation or the API problem detail.
