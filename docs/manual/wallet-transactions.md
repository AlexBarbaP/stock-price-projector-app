# Wallet: transactions

A **Transaction** is one entry in your history: a buy, a sell, a dividend or a fee. For now you record one through the API only; the Wallet screen comes in later tickets. Every call needs a logged-in session.

## Record a transaction

`POST /api/v1/transactions` records one Transaction by hand and answers `201` with the stored values. The `type` field picks the shape of the body. Unknown fields are refused.

| Type | Fields | Notes |
| --- | --- | --- |
| `buy` | `trade_date`, `symbol_id`, `quantity`, `price`, optional `fees` | `price` is per share, in euro. |
| `sell` | `trade_date`, `symbol_id`, `quantity`, `price`, optional `fees` | Refused if it takes your shares below zero (see below). |
| `dividend` | `trade_date`, `symbol_id`, `amount` | The total euro received. |
| `fee` | `trade_date`, `amount`, optional `symbol_id` | A fee with no Symbol is kept in your account ledger. |

- **Euro only.** `currency` may be left out or set to `EUR`; anything else is refused.
- **Positive numbers.** Quantity, price and amount must be above zero; fees may be zero (the default). At most 12 digits each.
- **Rounding.** Values are rounded when stored: quantity to 6 decimals, price to 4, money (amount, fees) to 2 (cents). The answer shows the stored values.
- **The Symbol must be tracked.** Add it first (see [Symbols](symbols.md)). An unknown or removed `symbol_id` is refused with a validation error on `symbol_id`.
- **Fees.** Fees are recorded, but they are not part of the cost basis or the gain; they are counted as Fees paid.

## When it is refused

- **Selling more than you hold** answers `422` with type `negative-holding` and the fields `held` and `requested` (share quantities) and `trade_date`. Nothing is saved. On one day, buys count before sells, so a buy and a sell on the same date never fail for order alone.
- **Invalid values** (a non-euro currency, a zero quantity, a missing field) answer `422` with the reason.
- **Two changes at once** answer `409` ("The ledger changed meanwhile; try again."). Nothing is saved; repeat the call.

Recording a Transaction also publishes a `portfolio.TransactionRecorded` event for the other parts of the app. Holdings and the Wallet screen come in later tickets.
