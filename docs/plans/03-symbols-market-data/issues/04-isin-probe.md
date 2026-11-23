# 04: Probe the owner's ISINs against Yahoo, findings ADR

**Spec:** docs/specs/03-symbols-market-data.md (Grill Decisions override the body)
**Plan:** docs/plans/03-symbols-market-data/plan.md ("Shared contract for tickets 01–12" is binding)

**What to build:** A small probe tool `backend/tools/probe_isins.py` that reads ISINs from the git-ignored file `backend/tools/probe/isins.local.txt` (add the path to `.gitignore`), runs `search`, `daily_history` and `quote` through `YahooMarketDataProvider` for each listing found, and prints a coverage table (ISIN found by search, listings and currencies, first trading date, history gaps, quote available). Recording mode writes anonymised cassettes for a representative subset. This task needs the owner.

**Blocked by:** 03

**Status:** open

- [ ] The implementer's first step is a hard stop: `python3 scripts/backlog_check.py raise 03 04 --question "Paste the ISINs (one per line) into backend/tools/probe/isins.local.txt and confirm; may the findings ADR name the ISINs, or only count them?" --options "name ISINs | counts only"`. Nothing else is done until it's answered.
- [ ] `isins.local.txt` is git-ignored and never committed, copied or printed into logs; the committed tool has no ISIN list of its own.
- [ ] The probe runs against Yahoo only to record, inside the sandbox's allowlisted hosts.
- [ ] Only anonymised cassettes (no cookies, tokens, quantities, amounts or positions) and the findings are committed; holdings never appear.
- [ ] The tool has a unit test against a cassette or the fake provider (no network).
- [ ] The daily request budget (500) is reviewed against the probe's call counts; any change is a decision recorded with `python3 scripts/backlog_report.py decision ...`.
- [ ] Doc-writer: ADR "Yahoo coverage of the owner's ISINs" with the findings (as the owner's answer allows) and whether a fallback adapter is needed (a fallback would be a new external service, so it's a separate hard stop, not part of this task).
