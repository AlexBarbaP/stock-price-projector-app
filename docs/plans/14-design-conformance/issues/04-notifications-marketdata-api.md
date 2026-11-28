# 04: Notification reference and settings link, password minimum, venue name, symbols by name, first trading date

**Spec:** docs/specs/14-design-conformance.md (Grill Decisions override the body)
**Plan:** docs/plans/14-design-conformance/plan.md (Contracts and the dropped-findings list are binding)

**What to build:** the backend fields the Login, Notifications and Symbols screens need.

- **identity:** the 12-character password minimum published in the registration schema (or a read endpoint) so the Register form checks it without hard-coding (story 46).
- **notifications:** a `reference` field on a notification (the error reference, or null); a link target for the market data settings, used by the provider-unavailable and price-update-failed kinds; the provider-unavailable title becomes "Provider limit reached"; "Price update failed, using stored data" keeps its wording (decision 15). No new kind; spec 12's duplicate rules are unchanged.
- **marketdata:** the venue name beside the exchange code on listings (search results) and symbols; the symbols list sorted by name; `first_trading_date` (or an equivalent hint) available while a backfill runs.

**Audit:** backend items in `audit/03-login-register.md` (Backend support), `audit/04-notifications.md`, `audit/05-symbols.md` (Needs backend summary, SY-58V); the venue names of IM-47 and IM-51.

**Blocked by:** None (can start immediately)

**Status:** open

- [ ] HTTP API tests for each new field or endpoint, including the session requirement; N+1 detector stays green
- [ ] `openapi.json` and the generated client regenerated (`make codegen`) in the same commit
- [ ] New columns nullable or defaulted; a destructive migration is a hard stop
- [ ] New domain terms added to `docs/GLOSSARY.md` first; doc-writer updates the context map if a published interface changes
