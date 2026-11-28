# 11: Carried-forward performance points and the import fields

**Spec:** docs/specs/14-design-conformance.md (Grill Decisions override the body)
**Plan:** docs/plans/14-design-conformance/plan.md (Contracts and the dropped-findings list are binding)

**What to build:** portfolio fields.

- **Performance:** a carried-forward flag on each point.
- **Imports:** the missing columns of an unrecognised file; the raw line of an unreadable row; per-product transaction counts; new and skipped counts per product with the chosen listing; the currency and venue of listing choices (venue name through marketdata's published interface, added by ticket 04); the earlier import date of a duplicate. All supported formats stay (decision 17).
- Behaviour fix, failing test first: an import with nothing new cannot be confirmed (the API reports it; ticket 17 shows "Nothing new to import").

**Audit:** Needs-backend items in `audit/07-import.md` and `audit/08-performance-box3.md` (PF-*).

**Blocked by:** None (can start immediately)

**Status:** open

- [ ] HTTP API tests for each new field or endpoint, including the session requirement; N+1 detector stays green
- [ ] `openapi.json` and the generated client regenerated (`make codegen`) in the same commit
- [ ] New columns nullable or defaulted; a destructive migration is a hard stop
- [ ] New domain terms added to `docs/GLOSSARY.md` first; doc-writer updates the context map if a published interface changes
