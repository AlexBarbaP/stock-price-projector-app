# 05: OpenAPI, codegen and SPA shell

**Spec:** docs/specs/00a-walking-skeleton.md (Grill Decisions 5, 8)

**What to build:** A typed contract from backend to frontend: the owner opens the SPA shell and sees backend readiness, fetched only through the generated client.

**Blocked by:** 02

**Status:** done

- [x] `openapi.json` (3.1) generated from the backend's typed models and committed
- [x] Vite + React + TypeScript strict SPA with TanStack Router, TanStack Query, Tailwind, shadcn/ui; pnpm with `packageManager` pinned
- [x] TS client generated with `@hey-api/openapi-ts` + TanStack Query plugin; no hand-written API types
- [x] Shell page shows readiness from `/api/v1/system/status`
- [x] `make codegen` regenerates `openapi.json` and the client; a check proves no diff on a clean tree
- [x] ADR: code-first OpenAPI and generated client
