# InlineWarning

shadcn `Alert` in four status tones, placed in the page flow next to what it is about.

Tones (each with its icon and a title or sentence that says the issue in words):
- `info`: fallback notices, "Suggested for a 3-month window: 3Y", backfilling history.
- `warning`: stale data, too few data points ("Only 180 daily closes in 6M — too few for the trend channel"), provider limit reached.
- `error`: something blocks progress: unreadable rows, non-EUR product, oversell. Use `role="alert"`.
- `success`: a finished multi-step action shown in place (Import complete). Quick confirmations use Toast instead.

Rules: say what happened and what to do next; one optional action (link button) on the right; never stack more than two alerts; inside a card for a model-specific warning, at the top of the page for page-wide issues (stale data). Not dismissible when the condition still holds.

Consumer provides: tone, optional title, message, optional action.
