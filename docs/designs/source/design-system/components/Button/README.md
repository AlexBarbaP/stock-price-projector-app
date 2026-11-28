# Button

shadcn `Button`: one `default` (primary) action per view, everything else `outline`, `secondary` or `ghost`.

Variants and where they go:
- `default` (navy `primary`): the one action the screen exists for: **Record sale**, **Create account**, **Log in**, **Confirm import**, **Save**.
- `outline`: secondary actions beside it (**Import CSV**, **Add transaction** when Record sale is primary).
- `secondary`: Cancel in dialogs and sheets.
- `ghost`: toolbar toggles (**Show as table**), icon-only row actions with an `aria-label`.
- `destructive`: Delete, only inside the confirmation dialog; the row action that opens it is `ghost`.
- `link`: in-text navigation ("Edit rates for 2026 in Settings").

Sizes: default `h-9` (`control-height`), `sm` `h-8` for table toolbars and pagination, `icon` 32×32.

States: disabled buttons that block a step must have the reason next to them (see InlineWarning); a pending button keeps its width and label ("Saving…"), it is not replaced by a spinner.

Consumer provides: label (verb first, sentence case), optional lucide icon at 16px left of the label, `onClick`/`type`.
