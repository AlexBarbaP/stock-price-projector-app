# AppSidebar

shadcn `Sidebar` (non-collapsible, `sidebar-width` 240px) holding the app navigation: **Dashboard, Wallet, Withdrawal plan, Import, Notifications, Settings**, then **Search symbols** and **Log out** at the bottom.

Anatomy: wordmark (simple mark + "ETF Sell Planner" in `sidebar-primary`; no logo beyond this), nav items 36px with a 16px lucide icon and label, footer group separated by `sidebar-border`.

States: active item (`aria-current="page"`) = `sidebar-accent` fill, `sidebar-accent-foreground` semibold text and a 3px `sidebar-primary` left bar; hover `sidebar-accent`; focus ring `sidebar-ring`. Notifications shows the unread count badge (`unread` fill, `aria-label="3 unread"`); no badge at 0. A not-yet-built screen shows a "Soon" tag (its page says "Coming soon") and is not a link (`aria-disabled`), used while the app is being built (spec 01).

Icons: Dashboard `layout-dashboard`, Wallet `wallet`, Withdrawal plan `calendar-range`, Import `upload`, Notifications `bell`, Settings `settings`, Search symbols `search`, Log out `log-out`.

Consumer provides: current route (TanStack Router `activeProps`), unread count from the API.
