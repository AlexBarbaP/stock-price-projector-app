---
name: milestone
description: Run the full gate and a fresh milestone review at the end of a milestone, then write the report (`/milestone <spec-id>`). Called by `/build`.
---

Wraps the Matt Pocock skill `mattpocock-skills:code-review` (correctness and architecture) plus `make gate`.

Steps, in the main checkout (the milestone's tasks have landed on `main`):

1. `python3 scripts/backlog.py milestone <spec>` for the current milestone, its tasks and the actual changed lines.
2. `make gate` on `main`. Keep `gate-report.md`.
3. Launch a fresh `milestone-reviewer` subagent (Opus, read-only plus tests) with pointers only: the spec, the plan, the milestone's commit range. It runs `mattpocock-skills:code-review` over the whole milestone diff for correctness and architecture fit (aggregate boundaries, ports, events, glossary terms), doing both axes inline itself (no Agent tool). It writes its findings to `.backlog/<spec>/reviews/M<n>.md` in the main checkout (git-ignored) and edits nothing.
4. `python3 scripts/backlog.py gate-result <spec> --milestone <M> --sha <main sha> --pass|--fail --report gate-report.md`.
5. Every gate failure and every finding that must be fixed becomes a fix-forward task, never a revert: write a ticket, then `python3 scripts/backlog.py add-task <spec> --slug S --title T --milestone <M> ... --ticket FILE`. Findings that are not required go to `backlog_report.py leftover`. The milestone stays open until those tasks land and a new passing `gate-result` exists.
6. `python3 scripts/backlog_report.py report <spec> --milestone <M> --gate-report gate-report.md --findings .backlog/<spec>/reviews/M<n>.md`.

Do not commit on `main`. Reports live in `.backlog/<spec>/reports/`.
