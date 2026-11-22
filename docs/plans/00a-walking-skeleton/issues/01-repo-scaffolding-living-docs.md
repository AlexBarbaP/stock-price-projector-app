# 01: Repo scaffolding and living docs

**Spec:** docs/specs/00a-walking-skeleton.md (see "Grill Decisions")

**What to build:** The repository's shape and the living documents agents rely on, so every later ticket has conventions to follow. An agent opening the repo finds where specs, plans, ADRs and the manual live, the ubiquitous language, the context map, and baseline instructions.

**Blocked by:** None (can start immediately)

**Status:** done

- [x] `docs/specs/`, `docs/plans/`, `docs/adr/` (template + index), `docs/manual/` (skeleton + code-area-to-page map) exist
- [x] `docs/GLOSSARY.md` seeded with the PRD key-concept terms only (functionality PRD + architecture PRD)
- [x] `docs/context-map.md` shows the seven contexts and the planned events between them as the PRDs describe
- [x] `CLAUDE.md` at the root: layout, hexagonal/DDD rules, glossary rule, money rule (decimals, rounding ADR), make targets, conventional commits, where specs and plans live
- [x] Versions pinned: `.python-version` (3.14), `.nvmrc` (26), `packageManager` (pnpm) once a package.json exists (may land in 05)
- [x] `.gitignore` covers `.env`, `.backlog/`, `private/`, build output, local volumes; `.env.example` committed
- [x] ADRs: modular monolith with hexagonal modules; accessibility best effort (Q9)
