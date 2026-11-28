# 01: Design reference files, tokens, fonts, formats, raw-palette rule, screenshot script

**Spec:** docs/specs/14-design-conformance.md (Grill Decisions override the body)
**Plan:** docs/plans/14-design-conformance/plan.md (Contracts and the dropped-findings list are binding)

**What to build:** the base every later task builds on. Every screen keeps working with its old markup but in the design's colours, fonts and number formats.

- **Design reference.** Copy `.backlog/design-audit/design-source/<design>/` (in the main checkout) to `docs/designs/source/<design>/` (artboards, `tokens.css`, `ds/` bundle, `canvas.json`, the design-system README, tokens and component notes; not the canvas runtime) and `.backlog/design-audit/designs/*.png` to `docs/designs/images/`. Add `docs/designs/README.md`: what is where, that the files say "ETF Sell Planner" while the app keeps "Stock Price Projector", how to run the screenshot script, and that a design change updates these files in the same change as the screen.
- **Tokens.** Every token in the design system's `tokens.json` becomes a CSS variable and a Tailwind v4 theme value under its design name (colours including sidebar, unread, skeleton, status subtle/text/border, valuation labels with Underpriced in blue, gain/loss, model and chart tokens; type scale; spacing; radius; shadow). The app's own palette goes. Every feature file moves from raw palette classes to tokens.
- **Raw-palette rule.** An ESLint rule (or Vitest scan) that fails on raw Tailwind palette classes (`bg-red-500` and the like) and hex/rgb/oklch literals in `src/features/**` and `src/routes/**`, with a planted-violation test. Part of `pnpm run lint` and so of `make check`.
- **Fonts.** `@fontsource/ibm-plex-sans` and `@fontsource/ibm-plex-mono` (approved), only the weights the designs use; base 14px; a tabular-numerals utility. Inter references removed.
- **Formats.** `lib/format.ts` per the plan's Formats contract; all callers migrated (signed money "+€ 412,00" / "−€ 412,00", whole share counts with no trailing zeros, multipliers and Box 3 rates with two decimals, prices up to 4 decimals per ADR 0004).
- **Screenshot script.** A committed Playwright script under `frontend/` (for example `frontend/scripts/screenshots/`) that starts a throwaway Compose project, seeds fake data, logs in, and captures every route and the states covered by `.backlog/design-audit/tools/shots.cjs`, `states.cjs`, `notif.cjs`, `import2.cjs` and `wptables.cjs` (use them as the starting point) at 1440px into a git-ignored folder, then tears down. Fake data only (the fake-identifier scan applies). A review aid, not part of `make check`.

**Audit:** `audit/00-design-system.md` section A (DS-01 to DS-17), section B (DS-18 to DS-21); `audit/01-shell-dashboard.md` SH-01 to SH-04; token findings repeated in other reports (VA-68, VA-69, WA-58, WP-74, WP-75) as far as they are tokens.

**Blocked by:** None (can start immediately)

**Status:** open

- [ ] `docs/designs/source/` and `docs/designs/images/` committed (69 images), README written
- [ ] Token test: each design token name resolves to its design value (read from the committed `tokens.json`)
- [ ] Lint rule test with a planted violation; `make lint` green on the whole tree
- [ ] Test that the built CSS loads only bundled font files (no external font host)
- [ ] `lib/format.ts` unit tests for every rule in the Formats contract
- [ ] Screenshot script runs end to end and writes images for every route
- [ ] Existing page tests and e2e journeys green
- [ ] Doc-writer: `code-area-map.md` (format module, designs folder) and any manual wording on number formats
