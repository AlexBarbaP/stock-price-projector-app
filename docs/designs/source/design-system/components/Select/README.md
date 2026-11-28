# Select

shadcn `Select` (Radix) for picking one of a short fixed list; shadcn `Combobox` (`Command` in a `Popover`) when the list is long or searchable (symbol filter, symbol in the transaction form).

Used for: default model, Box 3 year picker, transaction filters (symbol, type, source), window unit inside SellWindowInput.

Rules: trigger looks like an Input (`input` border, `control-height`, chevron icon); menu on `popover` with `shadow-md`; selected item has a check; options use glossary names exactly ("Log-linear trend channel", "Monte Carlo GBM", "Record high / drawdown", "Technical indicators").

For 2–7 visible choices that change a view (period presets, All / Unread), use SegmentedControl instead.
