# 03: Yahoo Finance adapter (ACL) on recorded responses

**Spec:** docs/specs/03-symbols-market-data.md (Grill Decisions override the body)
**Plan:** docs/plans/03-symbols-market-data/plan.md ("Shared contract for tickets 01–12" is binding)

**What to build:** `YahooMarketDataProvider` in `app/marketdata/adapters/outbound/yahoo.py`, the only `MarketDataProvider` adapter: maps `yfinance` search, daily history (adjusted closes from a given day, `from_model_float` + `round_price`), delayed quote and listing resolution (including currency) into `Listing`, `PriceBar` and `Quote`; maps every provider exception to `ProviderError`; applies a per-call timeout (10 s). Wire it as the default provider in the app factory. Add `yfinance` (and `tzdata` if needed) as runtime and `pytest-recording` + `vcrpy` as dev dependencies (named in Grill Decision 17). Add `yfinance` to `EXTERNALS` in `backend/tests/architecture/contracts.py` (and regenerate the import-linter block) so the domain-purity contract covers it. Retries, breaker and budget come in ticket 08.

**Blocked by:** 01

**Status:** open

- [ ] Cassettes under `backend/tests/marketdata/cassettes/` recorded once against the allowlisted Yahoo hosts for public listings (a EUR listing on XETRA, the same fund's non-EUR listing, an unknown ISIN) and a provider error; tests replay them with recording off (`--record-mode=none` in CI and `make check`). No owner holdings appear anywhere.
- [ ] Adapter tests (seam 2): search by name, ticker and ISIN maps every field; history maps dates and adjusted closes to 4 dp Decimals; quote maps price and as-of; an unknown ISIN gives an empty result; an HTTP error maps to `ProviderError`.
- [ ] Before writing the adapter, verify that `vcrpy` intercepts the HTTP client `yfinance` uses. If it can't, or if `yfinance` needs a host outside `network_allowlist` (for example its cookie host), stop and raise a hard stop (`python3 scripts/backlog_check.py raise 03 03 --question ... --options ...`) with the options (wrap `yfinance`'s session; call Yahoo's JSON endpoints directly; add the host) instead of working around it.
- [ ] Recorded cassettes contain no cookies, crumbs or other tokens (filtered at record time); the fake-identifier scan passes.
- [ ] Architecture test: no module outside `app.marketdata.adapters` imports `yfinance`.
- [ ] Doc-writer: ADR "Yahoo Finance adapter and recorded responses" (ACL boundary, cassette policy, how to re-record); manual note on re-recording.
