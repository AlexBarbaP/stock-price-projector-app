# 0037. Yahoo coverage of example ISINs

- **Status:** accepted
- **Date:** 2026-11-25
- **Amended by:** [0042](0042-isin-search-follows-up-with-a-name-search.md): an ISIN search now also returns the fund's other listings, so the "one listing per ISIN" finding below no longer holds for the app's search.

## Context

[Spec 03](../specs/03-symbols-market-data.md) (Early probe) asks for a one-off run against real ISINs, with the coverage findings recorded here. The probe is `backend/tools/probe_isins.py`. It runs the app's real `search`, then `daily_history` and `quote` for each listing found, through `YahooMarketDataProvider`. It prints only dates, currencies, tickers and yes/no, never prices or quantities.

The owner allowed five ISINs to be named because they are public example ETFs, not holdings. The probe ran on 2026-11-25. Its input list stays in a git-ignored file, so the owner's own ISINs never enter the repository.

| ISIN | Found | Exchange | Ticker | Currency | First day | Last day | Bars | Gaps | Quote | Calls |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| IE00B4L5Y983 | yes | XLON | IWDA.L | USD | 2009-09-25 | 2026-11-23 | 4336 | 0 | yes | 4 |
| IE00BK5BQT80 | yes | XLON | VWRA.L | USD | 2019-07-23 | 2026-11-23 | 1854 | 0 | yes | 4 |
| IE00B3RBWM25 | yes | XLON | VWRD.L | USD | 2012-05-22 | 2026-11-23 | 3665 | 0 | yes | 4 |
| IE00B5BMR087 | yes | XMIL | CSSPX.MI | EUR | 2010-05-19 | 2026-11-23 | 4196 | 4 | yes | 4 |
| IE00BKM4GZ66 | yes | XLON | EIMI.L | USD | 2014-05-30 | 2026-11-23 | 3157 | 0 | yes | 4 |

20 provider calls in total. A gap is more than 5 calendar days between consecutive bars.

## Decision

Findings:

- All five ISINs were found, each with a quote and a full history from the first trading day.
- Each ISIN returned exactly one listing. Search keeps only the ticker that Yahoo's ISIN search lists under that ISIN, so other venues (Xetra, Amsterdam) never appear. Choosing a specific exchange for an ISIN would need another way in.
- Four of five returned a USD listing on XLON (London). The spec allows only EUR listings to be added, so these are shown disabled with the reason "Only EUR listings can be added". Only IE00B5BMR087 (CSSPX.MI, XMIL, EUR) is addable. For an EUR investor this matters more than the "found" column suggests.
- IE00B5BMR087 has 4 history gaps. Their cause was not investigated.
- yfinance warned that `curl_cffi` is unavailable and fell back to plain requests. It worked.
- Cost is 4 calls per ISIN (search, listing metadata, history, quote). Since the search result cap rose to 20, one name search can cost up to 41 of the 500 daily calls. The daily budget stays at 500.
- The probe uses the app's real search, which silently drops listings whose metadata lookup fails. So "not found" can also mean "Yahoo lists it, but the details are unusable", not only "Yahoo does not know the ISIN".

Fallback adapter: none is needed for availability, based on these five. The open coverage risks are the single listing per ISIN and the non-EUR listings. A fallback provider would be a new external service, so it needs its own hard stop and is not decided here.

The owner may rerun the probe on their own ISINs at any time (see the [manual](../manual/probing-isin-coverage.md)) and revisit this decision if the results differ.

## Consequences

- Availability of Yahoo data for these funds is not a blocker for specs that follow.
- Adding a fund whose only Yahoo listing is non-EUR is impossible under the current rule. If that bites, the options are a second listing source or revisiting the EUR-only rule; each needs its own decision.
- The five results are a sample of public ETFs, not a guarantee for other funds.
