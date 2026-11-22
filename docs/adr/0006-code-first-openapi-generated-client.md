# 0006. Code-first OpenAPI and a generated TypeScript client

- **Status:** accepted
- **Date:** 2026-11-22

## Context

The SPA must never drift from the API (PRD A11, A12) and holds no hand-written API types. The backend already has typed Pydantic models and FastAPI routes, so the contract can come from code. Spec 00a, Grill Decisions 5 and 8.

## Decision

The backend is the source of truth. `python -m app.platform.openapi_export <path>` writes the app's OpenAPI 3.1 schema deterministically (sorted keys, 2-space indent, trailing newline) to `openapi.json` at the repo root, which is committed. `/health/*` is excluded from the schema. Operation IDs come from route function names in camelCase (`get_system_status` becomes `getSystemStatus`) via `generate_unique_id_function`, so generated names are stable. `@hey-api/openapi-ts` with the fetch client, SDK and TanStack Query plugins turns `openapi.json` into `frontend/src/api/generated/`, also committed. The client uses an empty base URL, so the SPA calls same-origin `/api/...`; Vite proxies `/api` to the backend in development. `make codegen` runs both steps; `make codegen-check` runs it and fails on any diff. A backend test asserts the committed `openapi.json` equals freshly generated output.

## Consequences

An API change without `make codegen` fails a backend test and `make codegen-check`. Frontend code gets typed query options and models for free, and renaming a route function renames the generated hook, so route names are part of the contract. Generated files are noisy in diffs but are never edited by hand. `@hey-api/openapi-ts` needs the JS TypeScript compiler API, so the frontend pins TypeScript 6.0.x until the generator supports TypeScript 7.
