---
id: "04"
title: "Wallet: transactions and holdings"
depends_on: ["03", "D02", "D05"]
prd_refs: [F10, F12, F13, F33, F34, F36, A4, A5, A6, A7, A10, P2]
modules: [portfolio]
---
# 04 — Wallet: transactions and holdings

> Grilled on 2026-11-23; see Grill Decisions.

## Problem Statement

The owner's transaction history is split between DEGIRO and Interactive Brokers. Shares held, average cost, gains, dividends and fees have to be worked out by hand. The withdrawal plan, Box 3 estimate and performance chart all need one correct record of the wallet first.

## Solution

The `portfolio` module keeps the wallet's transactions and derives holdings:

- **Transactions.** Each is a buy, sell, fee or dividend, with date, Symbol, quantity, price, amount and fees as its type requires, and a source: DEGIRO import, IBKR import or manual (F10). The owner adds, edits and deletes them by hand (F12).
- **Holdings.** Per Symbol: shares held, average cost, cost basis, current value, unrealized gain (€ and %), realized gain, dividends received and fees paid, plus portfolio totals (F13). Cost is the **average cost** (Functionality non-goals: no lot selection).
- **Current value** uses the latest price from `marketdata` through its published interface.
- **Screens.** The Wallet screen shows holdings and transactions. A Dashboard tile shows portfolio value.
- **Events.** Portfolio events let Taxation (07) and Withdrawal (10) keep their own projections.

## User Stories

1. As the owner, I want to add a buy by hand with date, Symbol, quantity, price and fees, so that purchases not in any import are recorded (F10, F12).
2. As the owner, I want to add a sell by hand with date, Symbol, quantity, price and fees, so that my sales are recorded (F10, F12).
3. As the owner, I want to add a dividend with date, Symbol and amount, so that income is tracked (F10).
4. As the owner, I want to add a standalone fee with date, Symbol where relevant, and amount, so that costs outside trades are tracked (F10).
5. As the owner, I want each transaction to show its source (DEGIRO import, IBKR import, manual), so that I know where it came from (F10).
6. As the owner, I want to edit a transaction, so that I can fix mistakes (F12).
7. As the owner, I want to delete a transaction after confirming, so that I can remove a wrong entry (F12).
8. As the owner, I want a sell that would take holdings below zero rejected with a clear reason, so that the wallet can't reach an impossible state (F26 invariant, A5).
9. As the owner, I want an edit or delete that would make any later holding negative rejected, so that the history stays consistent.
10. As the owner, I want the form to ask only for the fields the transaction type needs, so that entry is quick (F10).
11. As the owner, I want the amount derived from quantity × price for trades, with fees separate, so that I don't type redundant numbers.
12. As the owner, I want to pick the Symbol from my tracked Symbols, so that transactions always point at a real listing.
13. As the owner, I want to see per Symbol the shares held, so that I know my position (F13).
14. As the owner, I want to see the average cost and cost basis per Symbol, so that I know what I paid (F13).
15. As the owner, I want to see the current value per Symbol at the latest price, so that I know what it's worth (F13).
16. As the owner, I want unrealized gain in € and %, so that I see my paper profit (F13).
17. As the owner, I want realized gain from sales, so that I see what I've locked in (F13).
18. As the owner, I want dividends received and fees paid per Symbol, so that I see income and costs (F13).
19. As the owner, I want portfolio totals across all Symbols, so that I see the whole wallet at once (F13).
20. As the owner, I want the data age of the price used for the current value, so that I know whether values are stale (F9).
21. As the owner, I want a transactions list filterable by Symbol, type and date range, and paginated, so that I can find entries in years of history (A12).
22. As the owner, I want amounts always exact to the cent, so that totals match my broker (A10; Success measures).
23. As the owner, I want a Wallet screen with holdings and transactions, so that the wallet lives in one place (F33).
24. As the owner, I want a portfolio-value tile on the Dashboard, so that the overview shows my total (F33).
25. As the owner, I want closed positions (zero shares) still visible with their realized gain, so that past results aren't lost.
26. As the owner, I want a Symbol that has transactions protected from removal, so that history never points at nothing.
27. As the owner, I want the Wallet screen to load in under a second, so that it feels instant (F36).
28. As the owner, I want other parts of the app (tax, plan) to update when my transactions change, so that everything stays consistent (A6, A7).

## Implementation Decisions

- **Module:** `portfolio`, hexagonal (A2).
- **Aggregate:**
  - `Wallet`, the single wallet of the single owner. It holds the transaction ledger per Symbol, so the "never below zero" invariant can be enforced across the dated sequence (A5).
  - Commands: `RecordTransaction`, `EditTransaction`, `DeleteTransaction`. Each loads the Wallet (or the affected Symbol ledger), validates the whole dated sequence and saves it.
  - One command changes one aggregate.
  - See Open Questions for per-Symbol ledger aggregates as an alternative.
- **Transaction value object or entity:**
  - Type (buy, sell, fee, dividend), trade date, SymbolId (optional for a fee), quantity (decimal), price (Money), amount (Money), fees (Money), source (DEGIRO import, IBKR import, manual), and an external reference for duplicate detection by 05.
  - Construction validates the fields each type requires.
  - All Money is EUR (Functionality non-goals: no currency conversion). A non-EUR amount is rejected.
- **Average-cost rules (domain, pure):**
  - A buy adds quantity and adds (quantity × price + fees) to the cost basis.
  - A sell reduces quantity. It reduces the cost basis by quantity × average cost, and realized gain is proceeds − fees − quantity × average cost.
  - A dividend adds to dividends received.
  - A fee adds to fees paid.
  - The rounding policy follows the single documented policy from 00a (A10).
  - *Whether buy fees go into the cost basis is an Open Question.*
- **Holdings query (CQRS-lite, A4):**
  - Holdings are computed by a domain service over the transactions plus the latest prices. The prices come from `marketdata`'s published interface as a batch call for all held Symbol IDs (one call, P2).
  - Totals are computed in the domain, not the UI (A11).
- **Ports:**
  - `WalletRepository`.
  - `TransactionReadModel` (paginated, filtered).
  - `LatestPrices`: an outbound port in `portfolio` whose adapter calls `marketdata`'s published application API (A6).
  - Clock and ID generator.
- **Domain events published:** `TransactionRecorded`, `TransactionEdited` and `TransactionDeleted`, all carrying the Symbol and the affected date. Later, 07 (Taxation projection), 10 (plan recalculation) and 06 (performance) consume them through 02's outbox.
- **Symbol removal guard:** `portfolio` handles a `marketdata` check, or `marketdata` asks `portfolio`'s published interface, so that a Symbol with transactions can't be removed. The direction is decided in the grill.
- **Schema:**
  - The `portfolio` schema holds `transaction`, with indexes on (Symbol, trade date) and (trade date) and a unique partial index on (source, external reference) for 05.
  - It also holds the outbox.
  - Additive migrations only.
- **REST endpoints (`/api/v1`):**
  - `GET /transactions?symbol=&type=&from=&to=&cursor=&limit=`
  - `POST /transactions`
  - `PUT /transactions/{id}`
  - `DELETE /transactions/{id}`
  - `GET /holdings`: per Symbol and totals, with data age.
  - `GET /holdings/{symbolId}`
- **Frontend:**
  - The Wallet screen: holdings table (TanStack Table) with totals, a transactions list with filters, and an add/edit transaction form whose fields change with the type.
  - The Dashboard portfolio-value tile.
  - The record-sale quick action from Dashboard and Plan is 10's job. This spec provides the reusable sell form it will open.
- **Settings owned:** none.

## Testing Decisions

- **Seams (proposed — confirm in grill):**
  1. The `portfolio` application use cases (record, edit, delete transaction; get holdings) with in-memory fakes, including a fake `LatestPrices`.
  2. The HTTP API against real Postgres.
- **Unit with worked examples:** expected values are calculated by hand in the test, not recomputed the way the code computes them. For example:
  - buy 10 @ €100 with €2 fee, buy 10 @ €120 with €2 fee, sell 5 @ €130 with €1 fee;
  - the hand-calculated average cost, cost basis, realized gain and unrealized gain at €125 are asserted to the cent.
- **Property-based (Hypothesis):**
  - For any valid sequence of transactions, holdings are never negative.
  - Realized gain + unrealized gain = current value + proceeds + dividends − total invested − fees (the identity agreed in the grill).
  - Cost basis is never negative.
  - Deleting then re-adding a transaction restores the holdings.
- **Integration:** repository and read-model queries against real Postgres. The holdings query uses a constant number of queries regardless of how many Symbols are held (N+1 detector).
- **API:**
  - Create, edit and delete per type, with validation of required fields per type.
  - A sell below zero is rejected (422 problem).
  - An edit that breaks a later holding is rejected.
  - Pagination with the maximum page size.
- **Event flow:** a recorded transaction writes `TransactionRecorded` to the outbox in the same transaction.

## Acceptance Criteria

- [ ] Buy, sell, fee and dividend transactions can be added, edited and deleted by hand, with type-specific required fields and a source.
- [ ] No command can leave any Symbol's holding negative at any date.
- [ ] Holdings show shares, average cost, cost basis, current value, unrealized gain (€ and %), realized gain, dividends and fees per Symbol, plus portfolio totals, with the price's data age.
- [ ] All money is decimal and exact to the cent under the documented rounding policy, and the worked examples match.
- [ ] Property tests for holdings never negative and gains adding up pass.
- [ ] Transaction events are published through the outbox.
- [ ] The Wallet screen and the Dashboard portfolio-value tile work, and the Wallet is usable in under 1 s.
- [ ] A Symbol with transactions can't be removed.
- [ ] Glossary terms Transaction, Holding, Average cost, Cost basis, Realized gain and Unrealized gain are added. An ADR records the aggregate choice.

## Out of Scope

- CSV import → 05.
- Performance chart → 06.
- Box 3 estimate → 07.
- Record-sale quick action from Dashboard and Withdrawal plan → 10.
- Lot selection or tax per sale, and currency conversion (Functionality non-goals).

## Open Questions for the Grill

1. **Do buy fees go into the cost basis (raising the average cost), or are they only tracked as fees paid?** *Recommendation:* track them only as "fees paid" and keep the average cost on price × quantity, so F13's "fees paid" is meaningful and gains are shown before fees. The alternative (fees in the basis) matches some broker views. Decide against the owner's DEGIRO numbers.
2. **One Wallet aggregate, or one ledger aggregate per Symbol?** *Recommendation:* one aggregate per Symbol ledger. The negative-holding invariant is per Symbol, so contention and load size stay small.
3. **Which direction does the Symbol removal guard run?** *Recommendation:* `marketdata`'s `RemoveSymbol` asks a "Symbol in use?" query on `portfolio`'s published interface. That's a synchronous call through a published API, which A6 allows.
4. **Are fees without a Symbol allowed (account-level fees)?** *Recommendation:* yes, with an optional Symbol, counted in portfolio totals only.
5. **The exact identity for the "gains add up" property?** *Recommendation:* settle it as a worked example in the grill and use it as the property.
6. **How is a dividend's quantity and price shown?** *Recommendation:* amount only, with quantity and price left empty.

## Grill Decisions

Grilled on 2026-11-23. These override conflicting lines above (including the implementation bullets that add buy fees to the cost basis and the single `Wallet` aggregate).

1. **Buy fees are not in the cost basis.** Average cost = Σ(quantity × price) over the buys / shares held, maintained as a running average:
   - a buy adds `quantity` to shares and `quantity × price` to the cost basis;
   - a sell adds `quantity × (price − average cost)` to the realized gain, removes `quantity × average cost` from the cost basis and `quantity` from shares;
   - when shares reach zero the cost basis is zero, and the next buy starts a fresh average.
   Fees (on buys, on sells and standalone) are tracked only as **fees paid**. Realized and unrealized gains are before fees. Portfolio totals show fees paid separately.
2. **"Gains add up" identity**, per Symbol and in total, on unrounded values. With B = Σ buy quantity × price, S = Σ sell quantity × price, V = current value, D = dividends, F = fees paid:
   - realized gain + unrealized gain = V + S − B;
   - total result = realized + unrealized + D − F = V + (S − sell fees) + D − (B + buy fees) − standalone fees.
   **Worked example** (the unit test computes nothing; these numbers are typed in by hand): buy 10 @ €100 (fee €2), buy 10 @ €120 (fee €2), sell 5 @ €130 (fee €1), latest price €125.
   - Average cost (2,200 / 20) = €110.0000; after the sale, shares 15, cost basis 15 × 110 = €1,650.00.
   - Realized gain 5 × (130 − 110) = €100.00. Current value 15 × 125 = €1,875.00. Unrealized gain €225.00 = 13.64 % of the cost basis.
   - Fees paid €5.00. Identity: 100 + 225 = 1,875 + 650 − 2,200 = €325.00; total result 325 − 5 = €320.00.
   The property test asserts the identity within 10⁻¹² (Decimal division) for any valid sequence.
3. **One ledger aggregate per Symbol.** `SymbolLedger` holds one Symbol's transactions and enforces "never below zero at any date" over the dated sequence. Account-level fees (no Symbol) live in one `AccountLedger` that holds fees only. Each command loads and saves one ledger. An ADR records the choice.
4. **Symbol removal guard.** `marketdata`'s `RemoveSymbol` asks `portfolio`'s published `symbol_in_use(symbol_id)` through an outbound port (`SymbolUsage`) whose adapter calls `PortfolioApi`. A Symbol with any transaction is refused with a 409 problem and a reason.
5. **Account-level fees.** A fee's Symbol is optional. A fee without a Symbol counts in the portfolio totals' fees paid only.
6. **Dividends.** Amount only: date, Symbol (required) and amount; quantity and price stay empty. No withholding tax handling (the owner's ETFs pay no dividends; the type exists because F10 lists it).
7. **Same-date order** (proposed — owner to confirm at plan review). Within one trade date the ledger applies buys, then sells, then dividends and fees, then recording order. The negative-holding check and the average cost use this order.
8. **Edits keep type and Symbol** (proposed — owner to confirm at plan review). Changing either would touch two ledgers. The form shows them read-only when editing; to move a transaction, delete it and add a new one.
9. **Events carry a snapshot** (proposed — owner to confirm at plan review). `TransactionRecorded` and `TransactionDeleted` carry the transaction (ID, type, Symbol, trade date, quantity, price, amount, fees, source); `TransactionEdited` carries the before and after snapshots. Spec 07's per-day shares projection needs more than "Symbol and affected date". Spec 07's "changed" event is `TransactionEdited`.
10. **Published interface (`PortfolioApi` in `app.portfolio.application.api`, async)** for 03, 06, 07, 10 and 11:
    - `holdings() -> HoldingsView`: per-Symbol holdings and totals, as `GET /holdings` serves them.
    - `record_sell(command: RecordSell) -> TransactionRecordedResult`: records a manual sell through the same use case as `POST /transactions` (spec 10's record sale).
    - `symbol_in_use(symbol_id) -> bool` (the removal guard).
    - `cash_flows(period: DateRange | None) -> Sequence[CashFlow]`: one item per transaction with `transaction_id`, `trade_date`, `type`, `symbol_id`, `quantity`, `gross_amount` (quantity × price, or the amount), `fees` and a signed `net_amount` (buy −(gross + fees), sell +(gross − fees), dividend +amount, fee −amount). Spec 06's net invested (buys including fees − sale proceeds after fees) and spec 10's withdrawn (net proceeds after fees, plus dividends when the toggle is on) are sums over it.
11. **Missing prices and data age** (proposed — owner to confirm at plan review). A Symbol with no price yet (still backfilling) shows no current value or unrealized gain; the totals are then marked `incomplete`. Each row carries its price's as-of and data age; the totals carry the oldest as-of among held Symbols.
12. **Server-side amount preview** (proposed — owner to confirm at plan review). For trades the amount is quantity × price rounded to the cent, computed on the server. The form shows it through `POST /transactions/preview` (no write), as design D05 asks, so the frontend holds no arithmetic.
13. **Rounding.** Quantities up to 6 dp, prices and average cost 4 dp, money 2 dp, percentages 2 dp, `ROUND_HALF_EVEN` at the boundary only (ADR 0004). The ledger computes unrounded.
14. **Test seams.**
    1. The `portfolio` domain (ledgers, holdings calculation), pure: hand-worked examples and Hypothesis properties (never negative, gains add up, cost basis never negative, delete then re-add restores holdings).
    2. The `portfolio` application use cases (record, edit, delete, get holdings, the published interface) with in-memory fakes, including fake `LatestPrices` and fake `SymbolCatalog`.
    3. The HTTP API against real Postgres with the N+1 detector on.
    Plus Vitest + Testing Library for the screens with the generated client mocked. No Playwright journey in this spec (proposed — owner to confirm at plan review).
15. **Source and external reference.** Source is `degiro_import`, `ibkr_import` or `manual`. Manual entries have no external reference. A unique partial index on (source, external reference) is ready for spec 05's duplicate fingerprints.
16. **Symbol must be tracked** (proposed — owner to confirm at plan review). `RecordTransaction` checks the Symbol through `marketdata`'s published `symbol_summaries` (outbound port `SymbolCatalog`); an unknown Symbol is a 422 problem. Holdings take names and ISINs from the same call.
17. **Concurrency** (proposed — owner to confirm at plan review). A `ledger` row per Symbol (and one for the account ledger) carries a version; a command that loses the race gets a 409 problem.
18. **Transactions list filters.** Symbol, type, source (design D05) and date range, cursor-paginated with the platform's maximum page size.
19. **Reusable sell form.** The add/edit sheet is one component, `TransactionFormSheet`, with `lockedType`, `initialValues` and an optional `onSubmit` override, so spec 10's record-sale sheet opens it as a sell with Symbol, quantity and price prefilled and submits through its own endpoint.
20. **Dependencies named for the hard-stop check.** Frontend: `@tanstack/react-table`, `@radix-ui/react-dialog`, `@radix-ui/react-select`, `@radix-ui/react-alert-dialog` (shadcn/ui sheet, select and confirmation dialog) (proposed — owner to confirm at plan review).

## Further Notes

The "never sold below zero" invariant here is the same one F26 relies on for the plan. Sales recorded via 10's quick action go through this module's `RecordTransaction`.
