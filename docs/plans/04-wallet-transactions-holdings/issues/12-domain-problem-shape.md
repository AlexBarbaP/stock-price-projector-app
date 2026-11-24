# 12 Domain refusals as typed 422 problems (before the transaction form)

Milestone review M1 O1 (`.backlog/04/reviews/M1.md`); needed by ticket 10 (transaction form) to show refusals on the right field.

## Acceptance criteria

- A domain refusal on `POST`, `PUT` or `DELETE /api/v1/transactions` (invalid transaction values, untracked Symbol, changed type or Symbol on edit) returns a 422 whose body matches the OpenAPI schema the client is generated from: either the existing `ValidationProblem` shape with an `errors` list naming the field (`loc`) where one applies, or a declared `ProblemDetails` alternative — pick the one that lets the form attach errors to fields, and record the choice.
- `negative-holding` stays as it is (`held`, `requested`, `trade_date`).
- API tests assert the body shape for each refusal kind; `make codegen` run and the diff committed; the generated TS type matches the bodies.
- `make check` passes.
