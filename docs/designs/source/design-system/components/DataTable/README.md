# DataTable

shadcn `Table` driven by TanStack Table: sortable headers, an optional bold totals row, cursor pagination and an empty state.

Anatomy and rules:
- Header row on `muted`, `caption` text; sortable headers are buttons with a chevron and `aria-sort`. One sort at a time; the default sort is stated by the screen (holdings by value, transactions by date desc).
- Body rows 40px (`table-row-height`), `small` text, `border` rules, hover `accent`. Numbers right-aligned, tabular, unit in the cell.
- Symbol cell = name (500) over ISIN (`mono`, 11px). Rows that link (to the Symbol screen) make the name a link; the whole row is not a click target.
- **Totals row** in `<tfoot>`: `muted` fill, semibold, a 2px `input` rule above. Totals come from the API, never summed in the UI.
- **Emphasised row** (`ep-target`: comparison table's target-source row; `ep-current`: current plan month) on `target-source-subtle` with a strong rule or left bar.
- Pagination: cursor-based, Previous / Next with "1–25 of 140"; page size fixed by the API maximum.
- Toolbar above for filters (Select, DateRangePicker, SegmentedControl) and the section DataAgeBadge.
- Empty: in-table EmptyState ("No transactions match these filters" → Clear filters). Loading: Skeleton rows.
- Row actions: `ghost` icon button with a menu (Edit, Delete).

Consumer provides: column defs (TanStack `ColumnDef` with `meta.align`), rows, totals, sort state, page cursors.
