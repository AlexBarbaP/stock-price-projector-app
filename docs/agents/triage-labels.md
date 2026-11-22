# Triage labels

The skills use five triage roles. With no tracker, a label is the `Status:` line of a ticket file.

| Label in mattpocock/skills | Label in our tracker | Meaning |
| --- | --- | --- |
| `needs-triage` | `needs-triage` | The owner needs to evaluate this |
| `needs-info` | `needs-info` | Waiting on the owner for more information |
| `ready-for-agent` | `ready-for-agent` | Fully specified, ready for an unattended agent |
| `ready-for-human` | `ready-for-human` | Needs the owner (for example a hard stop) |
| `wontfix` | `wontfix` | Will not be actioned |

Ticket files written by `/plan` also use `open` and `done`; the build state of a task is in `.backlog/<spec-id>/state.json`, not in the ticket.
