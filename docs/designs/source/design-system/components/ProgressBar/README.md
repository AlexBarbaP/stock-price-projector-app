# ProgressBar

shadcn `Progress` extended with a hatched "projected" segment, for yearly withdrawal progress (Dashboard tile, Withdrawal plan summary).

Solid `primary` = withdrawn so far; hatched `chart-zoom` = projected by year-end; empty track = remaining shortfall. A text line always states the figures ("Withdrawn € 14.200,00 of € 24.000,00"), and the percentage sits right. The target is soft: a shortfall is shown neutrally, never in red.

Consumer provides: value, projected, max (all from the API), label.
