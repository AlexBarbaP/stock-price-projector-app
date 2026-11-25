# Probing ISIN coverage

A developer note. The probe checks how well Yahoo Finance covers a list of ISINs: whether each is found, which listing comes back, its currency, how far the history goes, whether it has gaps and whether a quote is available. Findings for five public example ISINs are in [ADR 0037](../adr/0037-yahoo-coverage-of-example-isins.md).

## Running it

1. Create `backend/tools/probe/isins.local.txt`. It is git-ignored, so your ISINs stay on your machine. Put one ISIN per line; lines starting with `#` are comments.
2. Run:

```
cd backend && uv run python -m tools.probe_isins
```

Add `--file <path>` to use a different list.

The probe prints a table with one row per ISIN and the number of provider calls used (about 4 per ISIN, against the daily budget of 500). It prints no prices, quantities or amounts. Run it as often as you like on your own ISINs.

## Reading the result

- "Not found" can mean Yahoo does not know the ISIN, or that it lists it with unusable details.
- Each ISIN shows one listing. Other exchanges for the same fund do not appear.
- A non-EUR currency means the app shows the listing but won't let you add it.
