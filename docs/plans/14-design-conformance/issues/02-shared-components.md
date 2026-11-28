# 02: One shared component per design-system component

**Spec:** docs/specs/14-design-conformance.md (Grill Decisions override the body)
**Plan:** docs/plans/14-design-conformance/plan.md (Contracts and the dropped-findings list are binding)

**What to build:** the shared components the designs use, in `src/components/ui/` (primitives, shadcn/Radix where one exists) and `src/components/` (app components), matched to `docs/designs/source/design-system/` and the `bundle.css` classes:

Button (primary, outline, ghost, destructive, link; default, sm, icon), Badge (neutral, info, success, warning, error), Card (title bar, help line), Input with prefix and suffix (numbers right-aligned, disabled muted), Select, Switch, RadioGroup and radio cards, SegmentedControl, Table (title bar, muted header row, compact rows, totals row, tabular numerals), Alert (title and body, tones), Toast (`sonner`, approved), Dialog, Sheet (title, subtitle, close, footer), Tooltip, Progress with a hatched projected segment, Stepper (done, current, blocked with a count), EmptyState, Skeleton, KpiTile, AdviceNotice (designed box), DataAgeBadge (clock icon, "Prices as of 21 nov, 18:35", stale tone), ValuationLabelBadge (filled, marker, score slot), the three-zone gauge, PageHeader (title, meta line, breadcrumb, actions bottom-aligned, minimum height 64px), Load more button. The Radix packages behind them are approved; nothing else new.

Screens are not rebuilt here. Existing components replaced in place (badge, button, card, input, skeleton, DataAgeBadge, ValuationLabelBadge, PageHeader, AdviceNotice) keep every screen working.

**Audit:** `audit/00-design-system.md` sections C to E (DS-22 to DS-39); shared-component findings in `audit/01-shell-dashboard.md` 2.7 and 2.8; WP-76 to WP-78.

**Blocked by:** 01

**Status:** open

- [ ] One component test per component: roles, variants, states, keyboard behaviour for the Radix-based ones
- [ ] Table and KpiTile tests assert tabular numerals; ValuationLabelBadge shows Underpriced in the blue token
- [ ] Existing page tests and e2e journeys green
- [ ] Doc-writer: `code-area-map.md` lists the shared components
