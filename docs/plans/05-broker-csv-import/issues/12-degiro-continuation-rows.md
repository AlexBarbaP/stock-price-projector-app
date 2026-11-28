# 12 DEGIRO: join wrapped text lines, and stop doubling "Line N:" (owner-reported)

The owner's real DEGIRO Transactions export wraps a long product name onto a second CSV record. The second record has every field empty except the Product column. Shape (synthetic values; the real file was not shared with any agent):

```
28-07-2023,15:36,FAKE FTSE ALL-WORLD UCITS - (USD),IE00BK5BQT80,XET,XETA,10,"103,4200",EUR,"-1034,20",EUR,"-1034,20","0,0000","0,00","-1,00","-1035,20",<uuid>
,,ACCUMULATING ETF,,,,,,,,,,,,,,
```

Today the second record is a row error, "The date is missing.", which blocks the whole import. The preview also shows "Line 41: Line 41: The date is missing." because the parsers put `Line N:` into the reason and the Import screen (`frontend/src/features/import/PreviewStep.tsx`) adds it again from the `line` field.

## Acceptance criteria

- DEGIRO Transactions parser: a record whose date is empty and whose only non-empty cell is the Product column continues the previous record. Its text is appended to the previous row's product name with one space, and it produces no row, no ignored row and no error. More than one continuation in a row joins in order.
- A continuation record with no previous trade record (straight after the header), or one with any other non-empty cell, stays a row error as today.
- DEGIRO Account statement parser: the same rule, for records whose only non-empty cells are text columns (Product and/or Description), appended to the previous record's matching column. A continued Description is classified on its full joined text.
- Put the shared "is this a continuation record" logic in `degiro_format.py`; no duplication between the two parsers.
- The fingerprint is unchanged (product name is not part of it). The row's `line` stays the line of the first record.
- Row error reasons no longer start with `Line N:` in any parser (DEGIRO Transactions, DEGIRO Account, IBKR Flex); the `line` field carries it and the screen shows it once. Update the tests that assert the old text.
- Synthetic fixtures only; never read `private/`.
- `make check` green.
