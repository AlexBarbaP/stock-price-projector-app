# 13 Symbol search by ISIN finds every listing of the fund, including the EUR ones (owner-reported)

The Import Match step sends the owner to the Symbols page to add a missing product's listing. For the owner's ETFs the EUR listing cannot be found there, so the import cannot be matched (spec 05: "DEGIRO and IBKR exports in each agreed format import correctly").

Cause, verified against Yahoo on 2026-11-25 with the public ISINs below (`backend/src/app/marketdata/adapters/outbound/yahoo.py`, `search` and `_isin_for`):

- An ISIN query to Yahoo search returns one listing per fund, usually London in USD:
  IE00B3WJKG14 -> IITU.L; IE00BK5BQT80 -> VWRA.L (+ .SG); IE00B5BMR087 -> CSSPX.MI; IE00B4L5Y983 -> IWDA.L; IE00BWTN6Y99 -> HDLV.L.
- The EUR listings exist and Yahoo prices them in EUR: QDVE.DE, VWCE.DE, SXR8.DE (GER -> XETR), IWDA.AS (AMS -> XAMS), HDLV.DE. A name query finds them (for example "Invesco S&P 500 High Dividend Low Volatility" returns HDLV.DE).
- A ticker query (for example "SXR8") finds the listing, but `_isin_for` keeps it only if Yahoo's ISIN search lists that ticker, which it never does for these, and `yf.Ticker(t).get_isin()` returns "-". So the result is dropped.
- Adding by POST /symbols with ISIN, exchange and ticker works (resolve accepts an unconfirmable ISIN).

## Acceptance criteria

- An ISIN query also returns the fund's other listings: after the ISIN search, search Yahoo by the fund's name (from the ISIN hit) and keep each extra listing whose name from the provider's metadata equals the ISIN hit's name (normalised: case and whitespace). Those listings carry the queried ISIN. A listing of a different share class (for example Acc vs Dist, which has a different name) is not included.
- Results are de-duplicated by ticker. The existing rules still apply: a non-EUR listing is shown but cannot be added, already-tracked listings show as added, and the result cap stays.
- Provider budget: the extra name search happens at most once per ISIN query, and only when the ISIN search returned at least one listing. Respect the existing resilience and budget wrapper (`self._call`).
- Tests use the fake or recorded provider responses already used for `yahoo.py` (no live network in tests). Cover: an ISIN query returning the London USD hit plus the Xetra and Amsterdam EUR listings found by name; a same-name-prefix different share class left out; a name search that fails or is unavailable still returning the ISIN hit.
- Ticker and name queries are unchanged by this task. If you find a small, safe way for a ticker query to keep a listing whose ISIN can be confirmed by the same name rule, note it as a leftover rather than building it.
- The doc-writer step records the name-matching rule in an ADR (it amends ADR 0037's coverage finding) and updates `docs/manual/symbols.md` (Searching).
- `make check` green.
