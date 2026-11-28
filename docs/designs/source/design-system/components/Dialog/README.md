# Dialog

shadcn `AlertDialog` for confirmations (Delete transaction) and shadcn `Dialog` for short focused tasks that need no side context.

Rules: title is the question ("Delete this transaction?"); the description identifies exactly what is affected and the consequence; buttons right-aligned, Cancel (`secondary`) then the action, which names the verb ("Delete transaction"). Destructive actions use the `destructive` variant only here. `dialog-width` 440px, `radius-xl`, `shadow-lg`, `overlay` scrim. Focus starts on Cancel for destructive dialogs; Esc closes.

Forms with several fields (add transaction, record sale) use Sheet instead, so the table behind stays visible.

Consumer provides: title, description, confirm label, onConfirm.
