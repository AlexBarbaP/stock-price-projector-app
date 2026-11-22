# Plan: 90 Smoke

**Spec:** [docs/specs/90-smoke.md](../../specs/90-smoke.md)

Approved by the owner on 2026-11-22.

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | All four smoke tasks landed and the gate passed | 60 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | note-one | First note file | — | standard | | | 5 | M1 |
| 02 | note-two | Second note linking to the first | 01 | standard | | | 5 | M1 |
| 03 | badge-text | Badge text on a placeholder page | — | standard | ✓ | | 20 | M1 |
| 04 | nullable-column | Add a nullable column in one migration | — | standard | | ✓ | 30 | M1 |

## Decision log

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
