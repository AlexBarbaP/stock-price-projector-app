---
id: "D03"
title: Notifications screen
kind: design
depends_on: ["D00", "D02"]
blocks: ["02"]
source_specs: ["02", "03", "12"]
prd_refs: [F9, F31, F32, F33]
---
# D03 — Notifications screen

> Design spec. Designed with Claude as a claude.ai Design artifact on the D00 design system, then validated by the owner. Status lives in docs/BACKLOG.md.

## Screens and content (from specs 02, 03, 12)

- List, newest first, paginated, with an All / Unread filter. Each item has a type icon, title, short message, time and a link to the related screen (Symbol, Withdrawal plan, Wallet) where there is one. Mark read per item, and mark all read.
- Notification kinds the design must cover:
  - Limit price reached (12).
  - Valuation label changed (12).
  - New plan month begins (12).
  - Price update failed, using stored data (03).
  - Provider limit reached (03).
  - Background job failed after retries, i.e. dead-lettered (02).
  - Unexpected error (02).

## States

Unread vs read items, empty ("No notifications"), loading, all read.

## Design prompt

> Using the D00 design system and the D02 shell, design the **Notifications** screen of a desktop-only ETF sell-planning app. Nothing is sent outside the app; this list is the only place notifications appear.
>
> A list, newest first, with an All / Unread filter, "Mark all as read", and pagination. Each item: icon by kind, title, short message, relative time, unread dot, "Mark as read", and a link to the related screen. Show one of each kind, with fake data:
> - "Limit price reached": "Example S&P 500 UCITS ETF closed at €98.62, above this month's limit €98.40." → Withdrawal plan
> - "Valuation label changed": "Example Tech Sector UCITS ETF is now overpriced (score +41)." → Symbol
> - "New plan month": "December plan is ready: sell ≈ €1,950." → Withdrawal plan
> - "Price update failed": "Market data unavailable. Showing prices from 20 Nov." (warning)
> - "Provider limit reached" (warning)
> - "Background task failed after retries" (error) and "Unexpected error" (error), with a short technical reference ID.
> Frames: mixed unread/read list; Unread filter; empty state; loading skeleton.

## Validation checklist (owner)

- [ ] Actionable notifications (limit reached, new month) stand out from technical ones.
- [ ] Every item links to where I act on it.

## Design artifact

- Link: https://claude.ai/artifact/WSfTEDiApoLNQTcr2cwTGe
- Approved on: 2026-11-22
