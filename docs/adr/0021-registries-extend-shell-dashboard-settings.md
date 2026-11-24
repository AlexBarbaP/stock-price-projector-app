# 0021. Registries extend the navigation, Dashboard and Settings

- **Status:** accepted
- **Date:** 2026-11-23

## Context

Spec 01 builds the authenticated shell, but most of its content comes from later specs: screens, Dashboard tiles and Settings sections. Specs run in parallel as separate tasks. If each spec edited the shell, Dashboard or Settings page, they would conflict, and the shell would learn about every feature (spec 01, ticket 04; the plan's "Contracts with other specs").

## Decision

Three plain arrays in the frontend, each read by one page, form the extension points:

- `navItems` in `frontend/src/features/shell/nav.ts`: `{id, label, to, status}` with `status` `"ready"` or `"coming-soon"`. A spec adds a route and flips its item to `ready`.
- `dashboardTiles` in `frontend/src/features/dashboard/tiles.ts`: `{id, order, title, component}`. The page renders each tile in a card inside `Suspense`, so a tile may suspend on its own query.
- `settingsSections` in `frontend/src/features/settings/sections.ts`: `{id, title, order, component}`, selected by `?section=<id>`; `account` is first.

A spec pushes an entry from its own feature folder; the pages never import a feature. Shared form pieces live in `frontend/src/components/FormField.tsx` and `frontend/src/features/settings/SettingsSaved.tsx`, so Settings does not import from the auth feature.

## Consequences

- Later specs add a screen, tile or section by adding one entry and one component; the shell, Dashboard and Settings code stays untouched.
- The tile contract has no "has data" signal. The Dashboard shows its first-run state only while the registry is empty, so the first spec to register a tile hides it even without data. Extend the contract (for example an optional `hasData` hook) before then.
- `NavItem["to"]` is a literal union (`AppPath`, see the Update note below), so a new screen is edited in both places.
- Registries are frontend-only presentation lists and hold no business logic.

## Update 2026-11-24: nav-path union moved to `features/shell/paths.ts` (spec 01, ticket 10)

The literal union of the shell's own pages is no longer kept next to the route tree. It is the `AppPath` type in `frontend/src/features/shell/paths.ts`, with `PlaceholderPath` (`AppPath` without `/` and `/settings`) for the coming-soon routes. `NavItem["to"]` in `nav.ts` and `placeholderRoute` in `router.tsx` both import from it, so the nav registry and the router share one definition. A new screen still needs its path added there and its route added in `router.tsx`.

## Update 2026-11-24: tile "has data" contract (spec 01, ticket 11)

This replaces the Consequences bullet that said the tile contract has no "has data" signal.

- Each tile component receives `onHasData(hasData)`. The callback is stable and a tile calls it from an effect.
- "Has data" means real user data. For example, an unread badge reports `false` at 0 unread.
- A tile that has not reported yet counts as having data. The first-run message therefore appears only after the tiles have reported.
- The first-run state shows when no tile is registered, or when every registered tile has reported `false`.

Registering a tile no longer hides the first-run state by itself.

Each tile also renders inside an error boundary with a reset (`QueryErrorResetBoundary`, a Retry button, and a retry on remount), so one failing tile does not break the Dashboard; a tile that fails before reporting counts as having data.
