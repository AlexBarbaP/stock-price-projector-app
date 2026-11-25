# 0043. A missing product gets a one-click listing suggestion, not an automatic add

- **Status:** accepted
- **Date:** 2026-11-25

## Context

The Import Match step ([spec 05](../specs/05-import.md)) marks a product `missing` when no tracked Symbol has its ISIN, and sent the owner to the Symbols page to find and add the listing by hand. [ADR 0042](0042-isin-search-follows-up-with-a-name-search.md) made the EUR listings findable by ISIN. The broker's exchange code already says which listing the owner traded, so for most products the right listing is known.

The earlier matching rule never adds a Symbol by itself: adding is a deliberate owner action, it starts a Backfill and costs provider requests (A13, ADR 0034). The preview is also read often (every step, every "Check again"), so it must not call the provider.

## Decision

A missing product gets a **listing suggestion** (see the glossary): the single EUR listing of its ISIN on the Market Data exchange its broker code maps to. The Match step shows it with **Add and match** (and **Add all** for two or more), which adds it through `POST /api/v1/symbols` and reads the preview again. The app still never adds a Symbol automatically; one click by the owner is required. With no single listing the product shows the reason and the old "Search and add symbol" fallback.

Suggestions come from a separate endpoint, `GET /api/v1/imports/{id}/suggestions`, called on demand by the Match step when a product is missing. The preview read never calls the provider. The endpoint searches once per ISIN and only for missing products. Provider unavailability is a reason in a `200` answer, not an error.

Portfolio reaches the provider only through Market Data's published interface: `MarketdataApi.listings_of_isin`, behind a Portfolio outbound `ListingFinder` port. The rule (`suggest_listing`) is pure domain and uses Portfolio's own `Listing` copy.

## Consequences

- Most missing products are resolved without leaving the Import; the rest explain why.
- Preview reads stay free of provider calls and keep their bounded cost; the provider cost of the Match step is one search per distinct missing ISIN per request.
- A new synchronous Portfolio to Market Data edge is recorded in the context map. No event, table or migration.
- The suggestion rule trusts the broker-exchange mapping; an unknown code gives no suggestion rather than a guess.
- The provider search runs while the request's database transaction is open, as `/symbols/search` already does; moving it outside is a possible later refinement.
