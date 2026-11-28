# AppShell

The authenticated layout: AppSidebar on the left, a content column on the right with PageHeader and sections. Shown here with the Dashboard tile grid.

Layout rules (desktop only, 1280–1920 px):
- Grid `sidebar-width` (240px) + fluid content. The sidebar is fixed full-height; only the content scrolls.
- Content column: `max-width: content-max` (1440px), centred, `space-8` (32px) side gutters, `space-6` (24px) top padding and gap between sections.
- **Dashboard tile grid**: 12 columns, `space-4` (16px) gap. Row 1: three KPI tiles at 4 columns each (Portfolio value, Yearly progress, Unread notifications). Row 2: This month's plan at 7, Valuation labels at 5. At 1280 px every tile still shows full figures; at 1920 the column stays at 1440 max.
- Other pages stack full-width sections (cards or tables) with `space-6` between; two-column splits use 8 + 4 or 7 + 5.
- Settings uses a 3 + 9 split with SectionNav on the left.

Implementation: a TanStack Router root route for authenticated pages renders `<SidebarProvider><AppSidebar/><main><Outlet/></main></SidebarProvider>`.
