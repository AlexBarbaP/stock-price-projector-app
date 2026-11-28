# Badge

shadcn `Badge` for one or two words of category or status; the words carry the meaning, colour only groups.

Variants:
- `outline` / `secondary`: categories with no judgement: transaction type (Buy, Sell, Dividend, Fee), source (DEGIRO import, IBKR import, Manual), Planned, Duplicate.
- `info`: New, Estimate (Box 3 header), Suggested.
- `success`: Recorded, Matched.
- `warning`: Too few data points, Stale.
- `error`: Unreadable, Non-EUR (blocking).
- Count badge (`ep-count`, `unread` fill): unread notifications in the sidebar and on the Dashboard tile.

Don't use Badge for valuation labels or data age: they have their own components (ValuationBadge, DataAgeBadge).

Consumer provides: the label text, optional 12px lucide icon, the variant.
