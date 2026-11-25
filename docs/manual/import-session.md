# Import session

An **Import** is the first step of bringing a broker CSV export (DEGIRO or Interactive Brokers) into your [wallet](wallet.md). You upload the file, look at the preview, and either carry on or cancel. The Import screen arrives in ticket 05-05, so for now this is the API. Skipping duplicates and confirming come in later tickets, and nothing is written to your wallet by this step. Every call needs a logged-in session (401 without one).

## Upload

`POST /api/v1/imports` with `{"filename": "...", "content": "..."}`, where `content` is the file as text. Unknown fields are refused.

- **Size limit.** Up to 5 MB of content; larger answers `413`.
- **Format detection.** The app asks each supported parser whether it recognises the file. Exactly one must claim it. If none or several do, the answer is `422` with type `unrecognised-format`, and nothing is stored.
- **The file is not kept.** It is parsed and dropped when the request ends. Only the parsed rows are stored, and the content is never logged.
- Answers `201` with the preview.

## Preview

`GET /api/v1/imports/{id}` returns the same preview, also after a page reload:

- `rows`: every line turned into a transaction (kind, trade date, product, quantity, price, amount, fees);
- `ignored`: lines that are not wallet transactions (deposits, interest, and so on), each with its reason; they do not block;
- `errors`: lines that could not be read, each with line number and reason;
- `counts` of rows, ignored and errors, `created_at` and `expires_at`;
- `products`: the securities in the file, each with its match (see below);
- `can_confirm` and `reasons`: false, with the reasons, while any row error exists, while a product is unmatched (`ambiguous` or `missing`) or while a product is non-EUR.

## Products and matching

The preview lists each security in the file once, as a **product**: name, ISIN, the broker's exchange code and trade currency. Each product has a `key` (`<isin>:<broker exchange code>`), a `state`, the chosen `symbol_id` (when matched), `candidates` (your tracked [Symbols](symbols.md) with that ISIN) and a `reason` when it blocks. Matches are worked out again on every read, so adding a Symbol and reloading the preview updates them.

| State | Meaning |
| --- | --- |
| `matched` | A remembered choice applies, or exactly one tracked Symbol has the ISIN and sits on the exchange the broker code maps to. |
| `ambiguous` | You must choose: several tracked Symbols have the ISIN, or there is one but on another exchange, or the broker's exchange code is not known to the app. |
| `missing` | No tracked Symbol has the ISIN. Add one on the Symbols page, then read the preview again. |
| `non-eur` | The product trades in another currency. It cannot be imported. |

An unmatched (`ambiguous` or `missing`) or `non-eur` product keeps `can_confirm` false, with one reason per product.

### Choosing a Symbol

`PUT /api/v1/imports/{id}/products/{product_key}` with `{"symbol_id": "..."}` sets the product's Symbol and answers `200` with the updated preview. Unknown fields are refused. The choice is saved at once as a **remembered mapping** for this broker format, ISIN and exchange code, so later imports of the same product match without asking. Cancelling the import keeps it.

A remembered mapping applies only while its Symbol is still tracked with that ISIN. If you remove the Symbol, the mapping stops applying and the automatic rule runs again; choose a Symbol again if needed.

### Refusals

| Status | Type | Meaning |
| --- | --- | --- |
| 404 | | No such product in this import. |
| 422 | `symbol-not-tracked` | That Symbol is not tracked. |
| 422 | `product-match-refused` | The product is non-EUR, the Symbol has a different ISIN, or the Symbol is not listed in EUR. The detail says which. |

Expired and unknown imports answer `410` and `404` as before.

## Cancel

`DELETE /api/v1/imports/{id}` removes the import and changes nothing else. Fix the file and upload again.

## Expiry

An unconfirmed import lives 24 hours from creation. Expired imports are deleted the next time you start an import. Reading or cancelling an expired one answers `410`; one already deleted answers `404`.

## Problems you can get

| Status | Type | Meaning |
| --- | --- | --- |
| 422 | `unrecognised-format` | The file is not in a supported format, or matched more than one. Nothing was stored. |
| 413 | | The content is over 5 MB. |
| 410 | `import-expired` | The import is older than 24 hours. Start a new one. |
| 404 | | No such import (never existed, cancelled or purged). |
