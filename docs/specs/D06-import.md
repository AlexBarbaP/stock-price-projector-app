---
id: "D06"
title: Import screen
kind: design
depends_on: ["D00", "D02"]
blocks: ["05"]
source_specs: ["05"]
prd_refs: [F11, S7, F33]
---
# D06 — Import screen

> Design spec. Designed with Claude as a claude.ai Design artifact on the D00 design system, then validated by the owner. Status lives in docs/BACKLOG.md.

## Screens and content (from spec 05)

Five steps: **upload → preview → match → skip duplicates → confirm.**

1. **Upload:** drop or pick a CSV file. The format (DEGIRO or IBKR) is detected automatically. An unrecognised format is rejected as a whole, with the reason.
2. **Preview:** every parsed row (type, date, product, quantity, price, amount, fees) and every unreadable row with its reason. Counts of new, duplicate and unreadable rows. Any unreadable row blocks confirm (S7: nothing is half-imported).
3. **Match:** each product is matched to a symbol by ISIN + exchange. The owner is asked when a match is ambiguous (several listings) or missing (search and add the symbol). Non-EUR products block confirm.
4. **Duplicates:** rows already imported earlier are shown as skipped.
5. **Confirm:** a summary ("41 new transactions will be added, 12 duplicates skipped") and a success state linking to the Wallet.

## States

Unrecognised format, unreadable rows present (confirm disabled, with a reason), ambiguous match, missing symbol, non-EUR product, all duplicates (nothing to import), success, import session expired.

## Design prompt

> Using the D00 design system and the D02 shell, design the **Import** screen of a desktop-only ETF sell-planning app, as a 5-step stepper: Upload → Preview → Match → Duplicates → Confirm. Fake data only.
>
> 1. **Upload**: a drop zone "Drop a DEGIRO or Interactive Brokers CSV export". After upload, show "Detected: DEGIRO Transactions". Error frame: "Unrecognised file format. Nothing was imported." with a hint of the supported exports.
> 2. **Preview**: summary chips (38 new · 12 duplicates · 2 unreadable); a table of parsed rows (Type, Date, Product with the ISIN under its name, Quantity, Price, Amount, Fees, Status new/duplicate; spec 14: no separate ISIN column, as the artifact draws it); a separate "Unreadable rows" list with line number and reason (e.g. "Line 17: price is not a number"). When unreadable rows exist, Continue/Confirm is disabled with "Fix the file and upload it again. Nothing is imported while any row is unreadable."
> 3. **Match**: each product with its ISIN; a matched listing (exchange, ticker), an ambiguous case with a radio choice between two listings (XETRA vs Euronext Amsterdam), and a missing case with "Search and add symbol". A non-EUR product shows as blocking.
> 4. **Duplicates**: rows found in an earlier import, shown as skipped.
> 5. **Confirm**: "41 new transactions will be added. 12 duplicates will be skipped." Confirm button; success frame "Import complete" with "Go to Wallet".
> Frames for each step, plus the all-duplicates case ("Nothing new to import").

## Validation checklist (owner)

- [ ] I can compare the preview against my broker's own list before anything is saved.
- [ ] It's always clear why I can't continue.
- [ ] The match step makes the exchange choice obvious.

## Design artifact

- Link: https://claude.ai/artifact/8fdpoWJNT3f4N8Ye8UyaQy
- Approved on: 2026-11-22
