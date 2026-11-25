# 16 Yahoo adapter and resilience tidy (cleanup)

Leftovers from `.backlog/03/leftovers.jsonl` (n = item number). Read each item there for its full text and source review. Items already fixed on main are marked "verify": confirm with a test and say so in your report.

## Acceptance criteria

- Resilience: one announcement per outage: a failed half-open trial does not announce again (n62; decision recorded in decisions.jsonl). A `ProviderError` does not close a half-open breaker or reset the failure count (n43). The `ProviderNotices` port takes reason and until, not an exception (n67). Unavailability reasons are an enum, not bare strings (n45). `YahooMarketDataProvider` requires its Resilience, with notices and budget (n46). `OutboxProviderNotices` is built once (n44). A test proves `create_production_app` wires notices into Resilience (n47).
- Yahoo adapter: map pence currencies GBp→GBP and ZAc→ZAR (n31). `resolve` verifies the client ISIN (n32). A None missing-prices payload is a ProviderError (n42); a comment explains the remaining no-bars case (n30, n36). With curl_cffi disabled, a connection failure in the cookie fetch maps to ProviderUnavailableError (n29). No global yfinance settings at import (n40). The module helper doesn't call a public staticmethod (n25). The HTTP error test pins the exact error type (n27). Search returns up to 20 results as the spec allows (n28). Exchange codes are consistent, or the mix is documented (n24). Budget accounting for name searches is documented as per round trip (n26, per the recorded decision).
- Verify only: n18, n33, n34, n35.
- `make check` green. No financial values in logs.
