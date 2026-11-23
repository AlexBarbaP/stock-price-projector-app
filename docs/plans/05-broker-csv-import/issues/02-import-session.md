# 02: Import session: upload, format detection, preview, cancel, expiry

**Spec:** docs/specs/05-broker-csv-import.md (Grill Decisions override the body)
**Plan:** docs/plans/05-broker-csv-import/plan.md ("Shared contract for tickets 02–09" is binding)

**What to build:** the tracer bullet of the import flow in `portfolio`:

- the `BrokerStatementParser` port and the format detector;
- the `Import` aggregate (parsed rows, ignored rows, row errors, counts, created-at, expires-at), with its repository and table in the `portfolio` schema;
- `POST /imports`, `GET /imports/{id}` and `DELETE /imports/{id}`.

There is no real parser yet; tests register a fake parser. Matching comes in 03 and duplicates in 04.

**Blocked by:** —

**Status:** open

- [ ] `Import` aggregate: invariants live in the constructor and methods, with no public setters. `can_confirm` is false, with a reason, while any row error exists. An expired import refuses every action
- [ ] Format detector: exactly one parser must claim the file. If none or several do, the result is "unrecognised format" (422 `unrecognised-format`) and nothing is stored
- [ ] `POST /imports` takes `{filename, content}` through a typed request model, up to 5 MB (a 413 problem above that). The raw content is never stored or logged; only the parsed rows are persisted (Grill Decision 9)
- [ ] 24-hour TTL from the Clock. Expired imports are purged when a new import is created; `GET` or `DELETE` on an expired one returns 410 `import-expired` (Grill Decision 8)
- [ ] `DELETE /imports/{id}` (cancel) removes the import and changes nothing else
- [ ] Additive Alembic migration in the `portfolio` environment for the import table: rows as JSONB with decimals as strings, or child rows. No cross-schema references
- [ ] Seam (b) tests with in-memory fakes: rows and errors carried into the preview, counts, confirm blocked by row errors, expiry
- [ ] Seam (c) API tests with a real database and a fake parser: create, read, cancel, unrecognised format, oversize body, expired, and 401 without a session on every endpoint
- [ ] `make codegen` run and committed
- [ ] Glossary: Import, Parsed row, Ignored row, Row error, Import expiry. Manual and `code-area-map.md` updated (doc-writer)
