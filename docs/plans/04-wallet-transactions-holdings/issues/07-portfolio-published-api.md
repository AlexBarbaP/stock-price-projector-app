# 07: `PortfolioApi`: `holdings`, `record_sell`, `symbol_in_use`, `cash_flows`

**Spec:** docs/specs/04-wallet-transactions-holdings.md (Grill Decisions override the body)
**Plan:** docs/plans/04-wallet-transactions-holdings/plan.md ("Shared contract for tickets 01–11" is binding)

**What to build:** Complete the published interface in `app/portfolio/application/api.py`: `holdings() -> HoldingsView` (same use case as `GET /holdings`), `record_sell(RecordSell) -> TransactionRecordedResult` (through `RecordTransaction`, source `manual`), and `cash_flows(period: DateRange | None) -> Sequence[CashFlow]` (`gross_amount`, `fees`, signed `net_amount`, sorted by date, one query), with `ListCashFlows` and the read-model method. Result types are plain frozen dataclasses in the api module.

**Blocked by:** 05, 06

**Status:** open

- [ ] Use-case tests with hand-typed numbers: for the Grill Decision 2 transactions, `cash_flows` gives buys −1,002.00 and −1,202.00 and the sell +649.00; net invested (06's definition) = 2,204.00 − 649.00 = €1,555.00; withdrawn (10's definition) = €649.00.
- [ ] `record_sell` records a sell and publishes `TransactionRecorded`; an oversell raises `NegativeHoldingError`.
- [ ] `cash_flows` for a period runs one query (`query_budget`) and filters inclusively.
- [ ] A contract test exercises every `PortfolioApi` method through the published module only.
- [ ] Doc-writer: context-map note listing `PortfolioApi` and who uses each method.
