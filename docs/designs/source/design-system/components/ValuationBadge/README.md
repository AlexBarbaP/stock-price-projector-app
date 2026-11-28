# ValuationBadge

The valuation label (overpriced / on price / underpriced) as a badge with its word, optional score and a shape marker.

Meaning is the seller's view: **Overpriced is good news** (a good moment to sell), Underpriced means "better not sell now". So the scheme avoids red-means-bad:

| Label | Tokens | Marker | Reads as |
| --- | --- | --- | --- |
| Overpriced | `valuation-overpriced-subtle` bg, `valuation-overpriced-text` | filled diamond | sell opportunity |
| On price | `valuation-on-price-subtle` bg, `valuation-on-price-text` | filled dot | neutral |
| Underpriced | `valuation-underpriced-subtle` bg, `valuation-underpriced-text` | hollow ring | hold, skip this month |

Rules:
- Always show the word. The colour and marker are second and third signals (colour-blind safe).
- Show the score with sign (`+47`) when space allows: Dashboard valuation tile, Symbol summary, Withdrawal month table.
- The `solid` variant (white on `valuation-overpriced`) is reserved for the single most important call-out per screen, e.g. the Symbol summary strip; don't use it in tables.
- Never use `destructive` or `loss` red for any label.

Consumer provides: `label` (`overpriced` | `on_price` | `underpriced`, from the API), optional `score`.
