# Wallet: transactions

A **Transaction** is one entry in your history: a buy, a sell, a dividend or a fee. You add and edit them on the [Wallet](wallet.md) screen or through the API. Every call needs a logged-in session.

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
- **Domain refusals** (such as a non-positive quantity or a negative holding) also come back as a `ValidationProblem`: each entry in `errors[]` has a `loc` pointing at the field, for example `["body","buy","quantity"]`, or `["body"]` for a refusal about the form as a whole. The Wallet form shows these next to the field.
- **Two changes at once** answer `409` ("The ledger changed meanwhile; try again."). Nothing is saved; repeat the call.

Recording a Transaction also publishes a `portfolio.TransactionRecorded` event for the other parts of the app. The Wallet screen comes in a later ticket; your holdings are in [Holdings](holdings.md).

## Preview the amount

`POST /api/v1/transactions/preview` takes the same body as `POST /api/v1/transactions` and answers `200` with `{ "amount": ... }`, the transaction's amount rounded to the cent. The Wallet form uses it for the read-only amount of a buy or sell. It checks the body like recording does, including the negative-holding `422` for a sell larger than your holding, but it stores nothing and publishes no event.

To preview an edit, add `?transaction_id=<id>`: the preview replaces that transaction instead of adding a new one, so an edited sell is not counted twice. An unknown `transaction_id` answers `404`. Like the edit itself, the preview refuses a changed type or Symbol with the same `422` and detail.

## Listing transactions

`GET /api/v1/transactions` returns your Transactions, newest first: by trade date, and on the same date by ID. Every call needs a logged-in session. The answer is a page, `{ "items": [...], "next_cursor": ... }`.

Optional query parameters, all combined with "and":

| Parameter | Meaning |
| --- | --- |
| `symbol` | Only Transactions of this Symbol (its ID). |
| `type` | `buy`, `sell`, `dividend` or `fee`. |
| `source` | Where the Transaction came from (for example entered by hand or imported). |
| `from`, `to` | Trade dates, both inclusive (`YYYY-MM-DD`). |
| `limit` | Page size, 1 to 100; 25 when left out. |
| `cursor` | The `next_cursor` of the previous page. |

Each item holds the stored values (`id`, `type`, `trade_date`, `symbol_id`, `quantity`, `price`, `amount`, `fees`, `source`, `external_reference`) plus the Symbol's `symbol_name` and `ticker`. Those three Symbol fields are `null` for a fee without a Symbol and for a Symbol the app no longer knows. Quantity and price are `null` for dividends and fees.

- **Paging.** When `next_cursor` is `null` you have reached the end. Otherwise pass it back as `cursor`, with the same filters, to get the next page.
- **When it is refused.** A bad `limit` (below 1 or above 100), an unknown `type` or `source`, or a `cursor` that did not come from this API answers `422` with the offending field.

## Editing and deleting transactions

- `PUT /api/v1/transactions/{id}` replaces a Transaction's values. The body is the same as for `POST` (including `type` and `symbol_id`); it answers `200` with the stored values.
- `DELETE /api/v1/transactions/{id}` removes it and answers `204` with no body.

Both re-check the whole history in date order, not just the changed entry. A change that would make any holding negative is refused with `422`, type `negative-holding`, naming the `trade_date` and the `held` and `requested` quantities. For example, deleting a buy that a later sell needs, or moving a sell before the buy that covers it, is refused. Nothing is saved.

- **Type and Symbol cannot change.** An edit that changes either answers `422`; delete the Transaction and add a new one instead.
- **Unknown transaction** answers `404`.
- **Two changes at once** answer `409` ("The ledger changed meanwhile; try again."). Nothing is saved; repeat the call.
- **Source and external reference are kept** as they were; an edit does not change where the Transaction came from.
- Values are validated and rounded as when recording.
- **Editing without changing anything** leaves the Transaction as it is: nothing is saved and no event is published.

An edit publishes `portfolio.TransactionEdited` (the values before and after) and a delete publishes `portfolio.TransactionDeleted` (the deleted Transaction).
