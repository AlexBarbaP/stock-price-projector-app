# 02: Backend tracer — health, status, errors, logs

**Spec:** docs/specs/00a-walking-skeleton.md

**What to build:** A FastAPI backend that runs against PostgreSQL 18 and proves the API conventions end to end: probes, a typed status resource, consistent errors, bounded list shape and traceable logs.

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] uv-managed Python 3.14 project; FastAPI + Pydantic v2 on Uvicorn; SQLAlchemy 2.0 typed style
- [ ] `/health/live` returns OK while the process runs; `/health/ready` fails when the database is unreachable; both top-level, excluded from OpenAPI
- [ ] `/api/v1/system/status` (typed response, in OpenAPI) reports backend and database readiness
- [ ] Unknown routes and validation errors return RFC 9457 problem details
- [ ] Shared cursor-page response shape with a maximum page size (unit tested)
- [ ] Structured JSON logs; correlation ID per request from an incoming header or generated, on every log line; a filter/convention keeps secrets and financial values out
- [ ] A Compose `db` service (Postgres 18, localhost only) usable for local runs
- [ ] API tests against real Postgres via testcontainers cover the above
