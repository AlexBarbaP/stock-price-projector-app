# Import session

An **Import** is the first step of bringing a broker CSV export (DEGIRO or Interactive Brokers) into your [wallet](wallet.md). You upload the file, look at the preview, and either carry on or cancel. The Import screen arrives in ticket 05-05, so for now this is the API. Matching products to Symbols, skipping duplicates and confirming come in later tickets, and nothing is written to your wallet by this step. Every call needs a logged-in session (401 without one).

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
- `can_confirm` and `reasons`: false, with the reasons, while any row error exists.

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
