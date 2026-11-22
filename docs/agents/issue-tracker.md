# Issue tracker: local files

There is no issue tracker. Specs, plans and tickets are committed markdown files, and work lands through the local merge queue (no PRs, no push).

## Conventions

- Spec: `docs/specs/NN-name.md` (to-spec template plus front matter: id, title, depends_on, prd_refs, modules). Status lives only in `docs/BACKLOG.md`.
- Plan: folder `docs/plans/<spec-id>-<name>/` with `plan.md` (approval line, Milestones and Task graph tables, decision log) and `issues/NN-slug.md`, one file per ticket, numbered from `01`.
- A ticket's `Status:` line records its state. A `Blocked by:` line lists ticket numbers.
- Run state is git-ignored: `.backlog/<spec-id>/` (see the plan's shared contract).

## When a skill says "publish to the issue tracker"

Write the file under `docs/specs/` or `docs/plans/<spec-id>-<name>/`. Do it in the one docs task `<spec-id>-00-docs`, opened once by `make task-up` and kept open from `/spec` through approval and `/plan`. At the end of `/plan`: commit in that worktree (`git -C .worktrees/<spec-id>-00-docs commit ...`), `cd .worktrees/<spec-id>-00-docs && make ready`, then `make queue`. Never commit on `main`.

## When a skill says "fetch the relevant ticket"

Read the file at the path given, or `docs/plans/<spec-id>-*/issues/<NN>-*.md`.

## How work closes

A task lands when `make queue` fast-forwards `main`; the closing task `<spec-id>-99-close` sets the spec to `done`. There are no PRs.
