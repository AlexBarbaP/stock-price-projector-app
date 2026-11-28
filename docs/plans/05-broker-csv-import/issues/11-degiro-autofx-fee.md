# 11 DEGIRO Transactions: accept the AutoFX Fee column (owner-reported gap)

The owner's real English DEGIRO Transactions export has a column `AutoFX Fee` that the parser and the anonymiser do not know. Upload is recognised, then the preview shows "Line 1: Unknown column 'AutoFX Fee'." and nothing can be imported. The anonymiser refuses the same column, so the owner cannot make the samples ticket 09 waits for. This task must land before ticket 09 resumes.

Real English header, as the owner's export writes it (column names only; no real data was shared with any agent):

```
Date,Time,Product,ISIN,Reference exchange,Venue,Quantity,Price,,Local value,,Value EUR,Exchange rate,AutoFX Fee,Transaction and/or third party fees EUR,Total EUR,Order ID
```

Note: `Value EUR` has no empty currency column after it, `Exchange rate` is `0,0000` on EUR trades, and `AutoFX Fee` has no currency column (EUR). Numbers are quoted with a decimal comma, for example `"-1,00"`; the Order ID is a UUID.

Owner decisions: AutoFX Fee only (Spanish headers are out of scope; log a leftover). The AutoFX fee is a cost of the trade in EUR, so it is added to the row's fees.

## Acceptance criteria

- The DEGIRO Transactions parser accepts an optional `AutoFX Fee` column (Dutch: `AutoFX-kosten`; also the anonymiser's existing `AutoFX costs` spelling). A file without it parses as before.
- The row's fees are the transaction fee plus the AutoFX fee, both turned positive as today. Empty AutoFX is zero. A positive AutoFX value (a refund) is a row error, as for the transaction fee.
- A synthetic fixture with exactly the header above (fake products, fake UUID order IDs, made-up amounts) is detected as DEGIRO Transactions, parses with no row errors, and gives the expected fees for a row with AutoFX 0,00 and a row with a non-zero AutoFX fee.
- The anonymiser (`backend/tools/anonymise_export.py`, `degiro-transactions`) scales `AutoFX Fee`, so a file with the header above anonymises without refusing.
- The duplicate fingerprint is unchanged (fees are not part of it), so rows imported before this change stay duplicates.
- `docs/manual/import-session.md` (DEGIRO Transactions headers and fees) and `docs/manual/preparing-broker-samples.md` mention the column.
- Leftover logged: Spanish DEGIRO headers (owner's account exports in Spanish by default; switching DEGIRO to English is the workaround).
- `make check` green.
