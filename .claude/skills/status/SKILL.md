---
name: status
description: Show build progress, parked tasks, open hard stops, leftovers and the last full gate result (`/status [<spec-id>]`). If typing `/status` opens the built-in, ask for "the project status skill".
---

Wraps no Matt Pocock skill.

Run `python3 scripts/backlog_report.py status [<spec>]` and show the result. Add `--json` if you need to act on it. It reports progress per milestone, tasks in flight, parked tasks, open hard stops, leftovers, and the last full gate (milestone, SHA, result) with whether that SHA is the current `main`. Tell the owner to push only after a passing gate on the current `main`.

It reads run state in `.backlog/<spec>/`. The live `building` status comes from there and is never committed to `docs/BACKLOG.md`. Without a spec it lists every spec that has run state.
