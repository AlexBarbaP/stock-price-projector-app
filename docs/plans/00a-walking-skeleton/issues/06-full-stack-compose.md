# 06: Full stack in Compose

**Spec:** docs/specs/00a-walking-skeleton.md

**What to build:** One command runs the whole app on the laptop; the owner runs `make up`, opens localhost, and sees the shell report the backend is ready. Backups and restores work by hand.

**Blocked by:** 04, 05

**Status:** ready-for-agent

- [ ] Compose runs db, api and web (SPA built and served statically), bound to localhost; image tags pinned
- [ ] Compose project name, volume name and ports come from the environment (prep for 00d; no slot logic)
- [ ] `make up`, `make down`; `make dev` runs api with reload and Vite dev server on the host
- [ ] `make db-backup` writes a compressed pg_dump to the folder in `.env`; `make db-restore FILE=…` restores into an empty database
- [ ] Manual smoke: `make up` → browser on localhost shows "ready"
