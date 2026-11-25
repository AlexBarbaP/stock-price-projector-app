# 03 Manual: adjusted-close caveat and fee wording (M1 fix-forward, docs only)

From milestone review `.backlog/06/reviews/M1.md` B-1, NB-2 and NB-3. Docs only: no code changes.

## Acceptance criteria

- `docs/manual/performance.md` notes (Grill Decision 7, ticket 01):
  - past days use adjusted closes, so values before a split are inexact;
  - for distributing ETFs, past values are lowered by later distributions;
  - today's point uses the Latest price, so the last step can jump.
- The glossary ("Net invested", ~`docs/GLOSSARY.md:23`) and the manual (~`performance.md:16`) say that every fee Transaction is excluded, not just account fees. This matches the code and Grill Decision 1.
- The glossary entry "Portfolio value" says it values shares held at the end of each day. Spec 07's "portfolio value on 1 January" (holdings dated strictly before 1 January) is a different figure; name that figure differently or qualify the entry.
