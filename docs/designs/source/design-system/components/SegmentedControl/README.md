# SegmentedControl

shadcn `ToggleGroup type="single"` styled as a segmented track, for switching a view between a few named options.

Used for: analysis period presets **6M 1Y 3Y 5Y 10Y Max Custom** (Symbol screen, Wallet performance), notifications **All / Unread**, chart **Chart / Table**.

States: selected segment on `card` with `shadow-xs`; others `muted-foreground`; hover `foreground`; focus ring per segment. The **suggested** preset carries a small `status-info` dot plus the hint line "Suggested for a 3-month window: 3Y" under the control; picking another preset keeps the dot on the suggestion so the override is visible. **Custom** opens the DateRangePicker.

Rules: 2–7 options with short labels; never for actions; always exactly one selected.

Consumer provides: options, value, suggested value (from the API), onChange.
