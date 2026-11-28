# DataAgeBadge

Says how old the prices on screen are; always visible wherever prices or values are shown (Dashboard Portfolio value, Wallet holdings header, Symbol header).

States:
- **Normal**: `muted` fill, clock icon, "Prices as of 21 nov, 18:35".
- **Stale** (the provider failed or the quote is older than the refresh interval allows): warning colours, triangle icon, and the word in the text: "Stale: prices from 20 nov". Pair it with an InlineWarning at the top of the page when the whole screen relies on the stale data (D04, D08).

Consumer provides: the `asOf` timestamp and `stale` flag from the API (the backend decides staleness, the UI does not compute it).

Use a shadcn `Tooltip` on hover/focus with the full timestamp and source ("Last quote stored 21 nov 2026, 18:35").
