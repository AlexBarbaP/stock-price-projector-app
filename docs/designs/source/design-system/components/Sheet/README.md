# Sheet

shadcn `Sheet` (side="right", `sheet-width` 480px) for forms that edit one record while the list behind stays in view: **Record sale**, **Add / edit transaction**.

Anatomy: header (title, one-line context, close button), scrollable body with FormFields in a 2-column grid for short numeric fields, sticky footer with Cancel (`secondary`) and the primary action.

Record sale: prefilled from the month's suggestion (symbol, whole shares, limit price); the owner corrects price, shares, date, fees. Oversell is refused inline ("You hold 40 shares; you can't sell 55.") and the primary button stays disabled. After save: close, toast "Sale recorded. Plan updated.", and the plan refreshes.

Add transaction: a type SegmentedControl (Buy / Sell / Dividend / Fee) at the top; only the fields for that type show.

Consumer provides: title, description, form, submit handler; server-calculated preview values.
