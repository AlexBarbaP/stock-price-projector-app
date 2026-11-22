# 03: N+1 detector and fake-identifier check

**Spec:** docs/specs/00b-quality-gates.md (P2, W23)

**What to build:** Tests fail when a query shape repeats more than 3 times in one request or use case, and when fixtures/seeds contain an e-mail, IBAN or broker account number not on the committed fake list.

**Blocked by:** 01

**Status:** ready-for-agent

- [ ] SQLAlchemy listener normalising SQL to a query shape; a pytest fixture/middleware fails on > 3 repeats per request or use case; always on in DB-backed tests
- [ ] Guard tests: repeated query fails, batched query passes (container DB)
- [ ] The existing 00a lazy-raise test is referenced as the lazy-loading guard
- [ ] Fake-identifier scanner over fixtures, seeds and recorded responses with a committed fake list; planted e-mail/IBAN/broker-account fail; real tree passes
