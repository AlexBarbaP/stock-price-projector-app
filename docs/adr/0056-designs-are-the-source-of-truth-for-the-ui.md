# 0056. Designs are the source of truth for the UI, with recorded exceptions

- **Status:** accepted
- **Date:** 2026-11-28

## Context

Specs 01–12 were meant to build each screen to its approved design (D00–D09; backlog rule "Designs"). An audit on 2026-11-28 found about 625 differences between the designs and the built screens. The root cause was that the design system was never built in code (tokens, fonts, shared components, chart theme), and that implementers and reviewers had no copy of the designs to check against: the designs lived only as claude.ai Design artifacts. Where a design and a spec disagreed, nothing said which one won. Spec 14 fixes the screens; this ADR fixes the rule.

## Decision

Where an approved design and the built screen differ, the design wins, unless the owner has recorded an exception. The exceptions of 2026-11-28 are the table in spec 14's Grill Decisions (the app name stays "Stock Price Projector"; prices keep up to 4 decimals per ADR 0004; fiscal partner, the Symbols Remove action, labels for every added symbol and the per-ETF baseline figures stay as their specs say; lists keep "Load more" with no totals). A later exception is added to the spec that makes it and to its plan's decision log (W15).

The design source and a rendered image of every artboard are committed under `docs/designs/`. A design change updates those files in the same change as the screen. Shared UI comes from one component per design-system component; feature code uses the design tokens and no raw palette classes. A UI task's review compares screenshots of its screens with the committed design images.

## Consequences

- Implementers and reviewers can check a screen without access to the design artifacts.
- A UI task that needs a pattern the design system lacks adds it to the shared components, not to the feature.
- States with no design are built from design-system patterns and listed in the plan's decision log, so the owner can review them.
- The design files in the repository can drift from the artifacts if a design is edited without updating them; the artifact links in D00–D09 stay the origin, and the committed copy is what the build follows.
- Older spec lines that the exceptions or the designs contradict were amended with spec 14 (00a, 07, 10, D00, D04, D06, D08).

## Update 2026-11-29 (spec 14 cleanup task 29): tokens and the lint bans

- Size tokens are also Tailwind theme spacing values (`--spacing-*` in `index.css`): `w-sidebar-width`, `h-control-height`, `h-control-height-sm`, `h-table-row-height`, `min-h-header-height`, `w-auth-panel-width`, `max-w-content-max`, `w-sheet-width` and `w-dialog-width`. They are registered with tailwind-merge in `lib/utils.ts`, so a caller's class overrides them through `cn()` instead of both staying in the class list.
- `text-[13px]` and `text-[14px]` are banned in feature and route code in favour of `text-small` and `text-body`.
- The raw-palette ban now also covers `inset-shadow`, `drop-shadow` and `inset-ring` utilities, class names split over a string concatenation or a template, and named CSS colours (`"red"`) as the value of a colour style property.
- `noInlineConfig` is on for `src/features` and `src/routes` (tests excluded): no inline ESLint directive can switch these rules off in feature code.
