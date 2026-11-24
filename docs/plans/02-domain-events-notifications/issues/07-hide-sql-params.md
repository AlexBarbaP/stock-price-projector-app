# 07 Hide SQL parameters in logs; fix context map edges

Milestone review M1 findings L1 and L4 (`.backlog/02/reviews/M1.md`).

## Acceptance criteria

- The async SQLAlchemy engine (`app.platform.database`) is created with `hide_parameters=True`, so SQLAlchemy exceptions logged with tracebacks (for example by the dispatcher) never include bound parameter values (CLAUDE.md logging rule; Grill Decision 13).
- A test proves it: a failing statement's logged exception text does not contain a planted parameter value.
- Pydantic `ValidationError`s logged by the dispatcher do not include `input_value` (log the error type and field locations only).
- `docs/context-map.md`: remove the `identity` -> notifications `EventDeadLettered` edge (identity publishes no events) and draw the notifications self-subscription described in the text.
- `make check` passes.
