# Re-recording Yahoo cassettes (developer note)

The Yahoo adapter tests replay recorded responses ("cassettes") from `backend/tests/marketdata/cassettes/`. They never reach Yahoo: `make check` and CI run with `--record-mode=none`. Re-record only when Yahoo changes its responses and a test fails for that reason. Background: [ADR 0031](../adr/0031-yahoo-finance-adapter-and-recorded-responses.md).

## Command

Run from a session or machine that may reach the Yahoo hosts and `markets.businessinsider.com` (agents: only the allowlisted hosts, [ADR 0010](../adr/0010-network-allowlist.md)):

```
cd backend && uv run pytest tests/marketdata/test_yahoo_provider.py -k <test name> --record-mode=once
```

- `once` records a cassette only if its file does not exist. Delete the file first to re-record one test.
- `rewrite` replaces the cassettes of the selected tests. Always select with `-k`.
- Do not record the provider-500 cassette: it is the quote cassette edited by hand to a 500 (Yahoo cannot be made to fail).

## Redaction

Recording filters cookies, authorization and user-agent headers, the `crumb` and timestamp query parameters, drops `Set-Cookie` response headers and replaces the crumb response body with `REDACTEDCRUMB`. After recording, open the new file and check it holds no cookie or token. Run the fake-identifier scan (`make check`). Use public listings only, never an owner holding.

## Re-pin the expected values

The tests hold the expected values (bars, quote, listing fields) in `backend/tests/marketdata/test_yahoo_provider.py`. After a re-record, read the new numbers off the recorded JSON, update them (closes are rounded to 4 dp), and run `make check` with recording off to confirm the cassettes replay.
