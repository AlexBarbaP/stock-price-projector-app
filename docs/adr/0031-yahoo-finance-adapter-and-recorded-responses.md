# 0031. Yahoo Finance adapter and recorded responses

- **Status:** accepted
- **Date:** 2026-11-24

## Context

Spec 03 needs one `MarketDataProvider` adapter for search, daily history, delayed quotes and listing resolution (A13). Yahoo has no official API and gives no ISIN for a listing. Tests must not depend on the live service, and agents may reach Yahoo only to record responses ([ADR 0010](0010-network-allowlist.md)). Three things came up while building ticket 03-03:

- `vcrpy` cannot intercept `curl_cffi`, the HTTP client `yfinance` prefers.
- Name and ticker search results carry no ISIN, and the only source `yfinance` offers (a scrape of `markets.businessinsider.com`) is unreliable. The owner chose option B on hard stop `03-2`: allow that host and verify what it returns.
- A provider 500 cannot be provoked on demand.

## Decision

**Library and boundary.** `YahooMarketDataProvider` (`app/marketdata/adapters/outbound/yahoo.py`) is the only adapter and the only importer of `yfinance`; an architecture rule and the import-linter domain-purity contract enforce it. It maps Yahoo's names, exchange codes (to ISO 10383 MICs) and floats to `Listing`, `PriceBar` and `Quote` (`from_model_float` then `round_price`, 4 dp). Each blocking call runs in a worker thread under a 10 second timeout.

**HTTP client.** The module sets `YF_DISABLE_CURL_CFFI=1` before importing `yfinance`, so it uses `requests`, which `vcrpy` records. The variable is set in production too, not only in tests (leftover: the `requests` transport may meet Yahoo rate limits more often live, and a connection failure during the cookie fetch maps to `ProviderError`, not `ProviderUnavailableError`).

**Recorded responses.** Adapter tests (seam 2) replay `vcrpy` cassettes through `pytest-recording` in `backend/tests/marketdata/cassettes/`. `pyproject.toml` sets `--record-mode=none` by default, so CI and `make check` never reach the network, and every test, the history edge cases included, runs from a cassette or a fake. Recording is an explicit `--record-mode=once` or `rewrite`. Cassettes hold public listings only (an EUR listing on XETRA, the same fund's non-EUR listing, an unknown ISIN); no owner holding appears. Redaction at record time: the `cookie`, `authorization` and `user-agent` request headers, and the `crumb`, `period1` and `period2` query parameters, are filtered; `Set-Cookie` response headers are dropped; the short plain-text crumb body is replaced by `REDACTEDCRUMB`. Matching ignores headers and body. Each test starts with a cold `yfinance` session (singleton reset, cookie cache stubbed), so a cassette never depends on test order. The provider-500 cassette is the quote cassette edited by hand to a 500, because Yahoo cannot be made to fail and unknown tickers route through consent pages.

**Hosts.** Recording touches the Yahoo hosts and the ISIN lookup host listed in ADR 0010 (the cookie host `fc.yahoo.com` and `markets.businessinsider.com` were added for this task); nothing else.

**ISIN.** `search` by ISIN uses the query as the ISIN of every result. For a name or ticker, the ISIN comes from `yfinance`'s lookup (businessinsider), and it counts only if Yahoo's own ISIN search lists the same ticker under it; otherwise the result is dropped, because a `Listing` always has an ISIN. A transient lookup failure raises `ProviderUnavailableError`. `resolve` cannot verify an ISIN (Yahoo returns none), so it trusts the caller's ISIN and checks exchange and currency only.

**Error mapping.** Connection errors, timeouts and Yahoo rate limiting become `ProviderUnavailableError`; any other failure becomes `ProviderError`; a listing without a usable currency or a quote without price, time or currency is a `ProviderError`. `daily_history` returns `[]` when Yahoo says the range holds no bar (an empty chart, "Invalid input - start date ..." for a start after today, or "Data doesn't exist"). Yahoo itself returns that start-date error, not `yfinance`. The daily job asks for the day after the last stored one, which on an ordinary day has no bar, and spec 03 Grill Decision 3 skips such days, so it is not a failure. Retries, breaker and budget wrap the adapter in ticket 08.

## Consequences

- Tests are deterministic and offline; the cost is that cassettes go stale when Yahoo changes its responses. Re-recording is a manual step (see the manual's page on re-recording) and the expected values in the tests must be re-pinned by hand.
- The ISIN lookup is a fragile scraper dependency; search can lose results when it fails or is wrong, by design.
- Running the adapter in production on `requests` is an open leftover.
- A new Yahoo or lookup host needs ADR 0010 and its settings amended together.
