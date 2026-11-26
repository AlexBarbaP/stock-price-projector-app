# 12-08 Settings rerun path and metrics (cleanup)

Built from spec 12 leftovers (items n8, n12, n29). Backend: valuation and notifications.

## What to do

- n8: the settings subscription handles one `ValuationSettingsChanged` at a time, so several saves in one dispatcher pass each cost a full rerun. Make it a batch subscription (`subscribe_many`) that reruns once per pass. Keep the handler name for inbox identity (see ADR 0048), or record why it must change.
- n12: run the settings-path tests in `tests/daily_chain/test_precompute_cache.py` under the N+1 detector. Show a cache miss after a parameter change directly.
- n29: a settings rerun writes a valuation `chain_step` line. On a settings rerun, the notifications `chain_step` line carries `is_latest` (and `trading_day` where available) from the event, not a constant `true`.

## Acceptance criteria

- Each item is done with a test, or recorded as a decision with its reason.
- `make check` passes.
