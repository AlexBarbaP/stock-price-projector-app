"""When a Plan month counts as new: the rule behind the "New plan month" notification."""


def is_new_plan_month(announced: str | None, plan_month: str) -> bool:
    """True when `plan_month` is later than the last announced one, or none was announced yet.

    Plan months are `YYYY-MM`, so text order is calendar order (December 2026 < January 2027).
    A gap of several months is one new month: the caller names the latest.
    """
    return announced is None or plan_month > announced
