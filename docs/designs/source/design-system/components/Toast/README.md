# Toast

shadcn `Sonner` toast, bottom-right, for short confirmations after an action the owner just took.

Use for: "Sale recorded. Plan updated.", "Settings saved", "Transaction deleted", "Symbol added", a failed save with its reference ID.

Rules: success toasts auto-dismiss after 5 s; error toasts stay until closed. Title in `body-strong`, one optional detail line in `muted-foreground`. Never put figures the owner needs to act on only in a toast; the screen itself must update. Background events (limit price reached, failed jobs) are Notifications, not toasts.

Consumer provides: tone (`success` | `error`), title, optional description.
