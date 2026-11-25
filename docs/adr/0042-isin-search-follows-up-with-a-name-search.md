# 0042. An ISIN search follows up with a name search for the fund's other listings

- **Status:** accepted
- **Date:** 2026-11-25

## Context

[ADR 0037](0037-yahoo-coverage-of-example-isins.md) found that Yahoo's ISIN search returns one listing per fund, usually London in USD. The EUR listings (Xetra, Amsterdam) exist and Yahoo prices them in EUR, but an ISIN query never returns them. Only EUR listings can be added, so the Import Match step, which sends the owner to the Symbols page, could not find the listing it needs ([spec 05](../specs/05-import.md), ticket 13).

A ticker query finds the EUR listing, but the app can only keep it if Yahoo's ISIN search lists that ticker, which it never does for these, and the ISIN lookup on the ticker returns "-". So the ISIN cannot be confirmed from the ticker side.

## Decision

An ISIN search (and only an ISIN search) makes one more provider search, by the name of the first ISIN hit, and keeps each extra listing whose provider `longName` equals that hit's name after normalising case and whitespace. Those listings carry the queried ISIN. The follow-up runs only when the ISIN search returned a hit whose metadata has a `longName`. Only `longName` counts: `shortName` is often truncated and can drop the share class. Results are de-duplicated by ticker and the result cap stays at 20; the cap also bounds how many candidates get a metadata call.

A failed or unavailable name search, or a candidate whose metadata is unusable (including no usable currency), is skipped; the ISIN hit is still returned. Ticker and name queries are unchanged.

## Consequences

- An ISIN search now shows the fund's EUR listings as well as the London one, so the owner can add the listing the import needs. The existing rules still apply (non-EUR shown but not addable, tracked listings show as added).
- Risk accepted: a listing attached by name is not confirmed to have that ISIN by the provider, and `resolve` accepts an ISIN the lookup cannot confirm. Two different funds with an identical `longName` would be mixed up; matching on `longName` alone keeps share classes (for example Acc and Dist) apart, because their names differ.
- Provider cost: an ISIN search costs about 7 to 10 calls live (ISIN search, metadata of the hit, name search, metadata of each candidate) and at most about 23 of the 500 daily calls. Name and ticker searches cost what they did.
- This amends the coverage finding of ADR 0037 that each ISIN returns exactly one listing; ADR 0037's table is the probe's record at the time and stays as it is.
- A ticker query still cannot keep a listing it cannot confirm; whether the same name rule could confirm it is left as a possible follow-up.
