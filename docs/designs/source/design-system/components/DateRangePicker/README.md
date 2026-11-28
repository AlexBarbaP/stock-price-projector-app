# DateRangePicker

shadcn date range picker (`Popover` + `Calendar mode="range"`, react-day-picker) for custom analysis periods and the transaction date filter.

Trigger shows the range in the app date format ("1 jan 2023 – 21 nov 2026"). Two months side by side; weeks start on Monday; the range is filled with `accent`, endpoints with `primary`. Today has an outline. Future dates are disabled for analysis periods.

Single-date fields (transaction date, sale date) use the same Calendar in `mode="single"` with an Input that accepts typed dates `21-11-2026`.

Consumer provides: `from`, `to`, min/max, onChange.
