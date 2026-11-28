# PageHeader

The top of every authenticated page: optional breadcrumb, `page-title` h1, a meta line, and actions on the right.

Rules:
- Title is the screen name from the nav (Wallet, Withdrawal plan) or the entity (fund name on the Symbol screen).
- Meta line: counts, identifiers (ISIN in `mono`, exchange · ticker), the delayed quote, and the DataAgeBadge wherever prices show.
- Actions: at most one `default` button, plus `outline` / `ghost` secondaries; verbs in sentence case.
- Breadcrumb only for screens below a nav item (Symbol, Box 3 estimate).
- `header-height` min 64px; 24px gap to the first section.

Consumer provides: title, optional breadcrumb, meta nodes, actions.
