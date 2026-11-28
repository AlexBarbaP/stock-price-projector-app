# Design audit 01: app shell and Dashboard

Design: https://claude.ai/artifact/ThjQRL6hdgPt9vUi7Jucns (version 1795864622-0fa2), artboards `project/Shell.dc.html`, `Main.dc.html`, `Dashboard-empty.dc.html`, `Dashboard-loading.dc.html`, `Dashboard-stale.dc.html`, `Coming-soon.dc.html`, plus `canvas.json` (shell measurement note), `tokens.css`, `ds/etfplanner/components/bundle.css` (abbreviated below as `bundle.css:N`).
Code paths are relative to `frontend/src/` unless they start with `frontend/` or `docs/`.
App name difference ("ETF Sell Planner" vs "Stock Price Projector") is intentional and not reported.

## Visual check

Rendered images compared (design artboards in `scratchpad/designshots/`, app at 1440px with fake data in `scratchpad/shots/`):
- Filled: `shell--Main.png` vs `desktop-dashboard.png` and `state-dashboard-after-sale.png` (non-zero progress bar).
- Filled with unread notifications: `shell--Main.png` vs `state-dashboard-with-notifications.png` (3 unread; rows inserted with approximate wording, so only structure, badge, colours and layout judged).
- Empty / first run: `shell--Dashboard-empty.png` vs `empty-dashboard.png`.
- Loading: `shell--Dashboard-loading.png` vs `state-loading-dashboard.png`.
- Shell reference: `shell--Shell.png` (annotated layout) against the shell in all app shots.
- Phone: `phone-dashboard.png` (390px) has no design counterpart (the design is desktop-only); used for SH-24 only.
- Colours were sampled from the PNGs (e.g. design sidebar #eef1f4 vs app #ffffff; design primary #1f3d63 vs app #226185; app progress #008000 on #808080).

Results for the 68 existing findings: 48 confirmed, 13 not visible, 7 corrected (SH-03, SH-04, SH-24, DB-07, DB-14, DB-20, DB-39), 0 removed. New findings: 1 (DB-45V, extended by the notifications image).

Design states with no app image, so their findings remain source-only: `shell--Dashboard-stale.png` (DB-40 to DB-43), `shell--Coming-soon.png` (SH-14, SH-23), the Shell breadcrumb (SH-21), hover/focus states (SH-11), favicon (SH-05). Notification wording (DB-44) cannot be judged because the app rows use approximate copy. Also not visible from any image: DB-11, DB-33, DB-37.

Corrections in short: the "Prices as of" badge does render (DB-07; the owner's "missing" is not reproduced, it is mis-placed and mis-styled); the native progress bar renders green on grey with square ends (DB-14); at phone width the layout overflows and overlaps rather than just squeezing (SH-24); app skeletons are nearly invisible (DB-39); underpriced amber cannot be seen, only the outline style (SH-03); the app font is Inter-or-system, not strictly the system font (SH-04).

---

## 1. Global tokens and typography (affect the shell and every tile)

### SH-01 Token values differ from the design system
- Category: wrong style/token. Severity: high
- Visual: confirmed (Main vs desktop-dashboard; sampled pixels: app primary button #226185 teal-blue vs design #1f3d63 navy, page bg #f9fafb vs #f6f7f9, border #dee2e5 vs #dde2e8).
- Design: `tokens.css` defines hex tokens, e.g. `--background: #f6f7f9; --foreground: #17212b; --primary: #1f3d63; --muted: #eff2f5; --muted-foreground: #57636f; --border: #dde2e8; --input: #8b96a3; --ring: #2f6db5; --gain: #157a3e; --loss: #b1361e;` radius `--radius-lg: 8px`, shadows `--shadow-xs/sm/md/lg`.
- App: `index.css:15-51` uses different oklch values (e.g. `--primary: oklch(0.42 0.09 240)` described as "blue-teal", `--input: oklch(0.87 0.008 250)` (a light grey, while the design's `--input` is the dark `#8b96a3` used for outline-button borders), `--gain: oklch(0.52 0.11 160)`).
- Fix: replace the `:root` token values in `index.css` with the `tokens.css` hex values.

### SH-02 Design-system tokens missing entirely
- Category: wrong style/token. Severity: high
- Visual: confirmed (effects visible in Main vs desktop-dashboard: no sidebar tint, no unread blue, no skeleton colour, no status/valuation fills).
- Design: `tokens.css` has `--sidebar`, `--sidebar-foreground`, `--sidebar-primary`, `--sidebar-primary-foreground`, `--sidebar-accent: #e3e9f0`, `--sidebar-accent-foreground: #1f3d63`, `--sidebar-border`, `--unread: #1e63a6`, `--skeleton: #e6eaef`, `--status-{info,warning,error,success}{,-subtle,-text,-border}`, `--valuation-{overpriced,on-price,underpriced}{,-foreground,-subtle,-text}`, `--chart-zoom: #c9d1da`, `--accent: #e5ebf2`, `--accent-foreground`, `--target-source*`, layout tokens (`--sidebar-width: 240px`, `--content-max: 1440px`, `--header-height: 64px`, `--control-height: 36px`, `--table-row-height: 40px`).
- App: `index.css:11-92` defines none of these (only `--info/--success/--warning/--destructive`, `--label-*` and `--series-*`); no `--color-sidebar*`, `--color-unread`, `--color-skeleton`, `--color-status-*`, `--color-valuation-*` theme mappings.
- Fix: add the missing tokens and map them in `@theme inline` so Tailwind utilities (`bg-sidebar`, `bg-unread`, `text-status-warning-text`, ...) exist.

### SH-03 Valuation label colours wrong (underpriced is amber instead of blue)
- Category: wrong style/token. Severity: high
- Visual: corrected — overpriced and on price confirmed as outlined badges with no subtle fill (app overpriced border/text green, on price grey outline; Main vs desktop-dashboard); the amber underpriced colour is not visible (no underpriced label in any app shot).
- Design: `tokens.css` `--valuation-underpriced: #3b6694` (blue), `--valuation-overpriced: #1d7a45` (green), `--valuation-on-price: #6b7682` (grey), with `-subtle` fills and `-text` colours.
- App: `index.css:42-44` `--label-underpriced: oklch(0.65 0.13 70)` (amber/orange), `--label-overpriced: oklch(0.55 0.13 160)`, `--label-on-price: oklch(0.6 0.02 255)`; no subtle/text variants.
- Fix: replace `--label-*` with the design's `--valuation-*` set (base, foreground, subtle, text).

### SH-04 Font family wrong and not loaded
- Category: wrong style/token. Severity: high
- Visual: corrected — app text renders in a neo-grotesque sans (Inter or the system font, whichever the machine has), not IBM Plex Sans; the digits and "€" glyphs differ clearly from the design (Main vs desktop-dashboard). Finding stands either way.
- Design: `tokens.css` `--font-sans: "IBM Plex Sans", ...; --font-mono: "IBM Plex Mono", ...`, loaded from Google Fonts `IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600` (every artboard's `<helmet>`); body 14px/20px (`bundle.css:8`); tabular numerals on `.num, table, .ep-kpi-value` (`bundle.css:9`).
- App: `index.css:54-56` `--font-ui: "Inter", ui-sans-serif, ...`; `frontend/index.html` loads no font, so the system font renders. No mono font token.
- Fix: load IBM Plex Sans/Mono (Google Fonts link in `index.html` or a self-hosted package) and set `--font-sans`/`--font-mono` to them.

---

## 2. App shell

### 2.1 Favicon and document

#### SH-05 No favicon
- Category: missing element. Severity: medium
- Visual: not visible (no browser chrome in the screenshots).
- Design: the app mark is the wordmark icon (see SH-07); the owner wants it as favicon.
- App: `frontend/index.html:1-12` has no `<link rel="icon">`; there is no `frontend/public/` directory.
- Fix: add `frontend/public/favicon.svg` with the SVG below and `<link rel="icon" type="image/svg+xml" href="/favicon.svg" />` in `index.html`.

### 2.2 Sidebar container

#### SH-06 Sidebar width, background, padding and spacing
- Category: wrong style/token. Severity: high
- Visual: confirmed (Main vs desktop-dashboard: app sidebar is white #ffffff vs #eef1f4, right border at x=255 (256px) vs x=239 (240px)). Sticky behaviour not visible (pages do not scroll).
- Design: `Shell.dc.html` `<nav class="ep-sidebar" aria-label="Main" style="flex: 0 0 240px; width: 240px">`; `bundle.css:193` `.ep-sidebar { background: var(--sidebar) /* #eef1f4 */; color: var(--sidebar-foreground); border-right: 1px solid var(--sidebar-border); display:flex; flex-direction:column; padding: 16px 12px; gap: 4px }`. `canvas.json` note: "Sidebar: fixed 240px, full height, sidebar bg #eef1f4, 1px right border. Padding 16px top/bottom, 12px sides." The annotation in `Shell.dc.html`: "Sidebar 240px · fixed, full height".
- App: `features/shell/AppShell.tsx:17` `<aside className="flex w-64 shrink-0 flex-col justify-between border-r bg-card p-4">`: 256px wide, white card background, 16px padding on all sides, not fixed/sticky (scrolls with the page), and the `<nav aria-label="Main">` wraps only the list (`:22`), not the whole sidebar.
- Fix: 240px, `bg-sidebar`, `border-sidebar-border`, `py-4 px-3`, `gap-1`, sticky full height (`sticky top-0 h-screen`).

### 2.3 Wordmark and app icon

#### SH-07 App icon missing in the wordmark
- Category: missing element. Severity: high
- Visual: confirmed (Main vs desktop-dashboard, also Shell and Coming-soon: navy "L" tile before the name; app shows text only). The SH-07 SVG matches the rendered design mark (slanted L in a 22px navy rounded square).
- Design: every artboard has `<div class="ep-wordmark"><i></i>ETF Sell Planner</div>`. The icon is pure CSS (there is no SVG in the design):
  ```css
  /* bundle.css:195-196 */
  .ep-wordmark i { width: 22px; height: 22px; border-radius: var(--radius-sm) /* 4px */; background: var(--sidebar-primary) /* #1f3d63 */; display: grid; place-items: center; }
  .ep-wordmark i::after { content: ""; width: 10px; height: 10px; border: 2px solid var(--sidebar-primary-foreground) /* #fff */; border-top: none; border-right: none; transform: translate(1px,-2px) skewX(-12deg); }
  ```
  i.e. a 22 px navy rounded square with a white, slightly slanted "L" (left + bottom strokes, 2 px). A faithful SVG conversion (geometry computed from the CSS: 10 px box centred then moved +1/-2 px, border-box strokes, skewX(-12deg) about the box centre), usable both in the shell and as favicon:
  ```html
  <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 22 22" width="22" height="22" aria-hidden="true">
    <rect width="22" height="22" rx="4" fill="#1f3d63"/>
    <path d="M9.06 4 7.15 13H16.15" fill="none" stroke="#fff" stroke-width="2" stroke-linejoin="miter" stroke-linecap="butt"/>
  </svg>
  ```
  (In the shell, use `fill="var(--sidebar-primary)"` / `stroke="var(--sidebar-primary-foreground)"`, or simply reproduce the CSS above.)
- App: `features/shell/AppShell.tsx:19-21` `<p className="px-3 text-sm font-semibold tracking-tight text-primary">Stock Price Projector</p>`: text only, no icon.
- Fix: render the mark before the name in a flex row with 8px gap.

#### SH-08 Wordmark typography and spacing
- Category: wrong style/token. Severity: medium
- Visual: confirmed (Main vs desktop-dashboard: app wordmark is smaller and sits higher, 24px gap to the nav).
- Design: `bundle.css:194` `.ep-wordmark { display:flex; align-items:center; gap: 8px; padding: 4px 12px 16px; font-weight: 600; font-size: 15px; letter-spacing: -.01em; color: var(--sidebar-primary) }`.
- App: `AppShell.tsx:19` `text-sm` (14px), `tracking-tight` (-0.025em), `px-3` only; spacing to the nav comes from `gap-6` (24px) on the wrapper (`:18`).
- Fix: 15px semibold, -0.01em, padding 4/12/16, then the nav with only the sidebar's 4px gap.

### 2.4 Navigation items

#### SH-09 Nav icons missing
- Category: missing element. Severity: high
- Visual: confirmed (Main vs desktop-dashboard, Dashboard-empty vs empty-dashboard, Dashboard-loading vs state-loading-dashboard: every design nav row has a 16px stroke icon; app rows are text only).
- Design: each `.ep-nav a` starts with `<svg class="ep-i" viewBox="0 0 24 24">` (16x16, `stroke: currentColor; fill: none; stroke-width: 1.75; stroke-linecap: round; stroke-linejoin: round`, `bundle.css:23`; gap 12px). Exact markup per entry (`Main.dc.html`):
  - Dashboard: `<rect x="3" y="3" width="7" height="9" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/><rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/>` (= lucide `layout-dashboard`)
  - Wallet: `<path d="M19 7V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-3"/><path d="M3 7h16a2 2 0 0 1 2 2v3h-5a2 2 0 0 0 0 4h5"/>` (= lucide `wallet`, older version)
  - Withdrawal plan: `<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18M17 14h-6M13 18H7M7 14h.01M17 18h.01"/>` (= lucide `calendar-range`)
  - Import: `<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M17 8l-5-5-5 5M12 3v12"/>` (= lucide `upload`)
  - Notifications: `<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>` (= lucide `bell`)
  - Settings: `<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>` (= lucide `settings`, classic gear)
  - Search symbols (footer): `<circle cx="11" cy="11" r="8"/><path d="M21 21l-4.3-4.3"/>` (= lucide `search`)
  - Log out (footer): `<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>` (= lucide `log-out`)
- App: `features/shell/nav.ts:3-24` has no icon field; `AppShell.tsx:26-35` renders text only. `lucide-react` 1.77.0 is already a dependency (`frontend/package.json:28`).
- Fix: add an `icon` to each `NavItem` (inline SVG paths above, or the lucide equivalents rendered at 16px, stroke 1.75) and render it before the label.

#### SH-10 Nav item default state
- Category: wrong style/token. Severity: medium
- Visual: confirmed (Main vs desktop-dashboard: app labels are muted grey at rest vs the design's dark sidebar foreground; row pitch 40px vs 38px).
- Design: `bundle.css:197-198` `.ep-nav { gap: 2px }`, `.ep-nav a { display:flex; align-items:center; gap: 12px; height: 36px; padding: 0 12px; border-radius: 6px; color: var(--sidebar-foreground) /* #17212b */; text-decoration:none; font-weight: 500 }` at body size 14px.
- App: `AppShell.tsx:23` `gap-1` (4px between items); `:29` `gap-2 ... px-3 py-2 text-sm font-medium text-muted-foreground`: muted grey text instead of the dark sidebar foreground, 8px icon gap, height from padding rather than a fixed 36px.
- Fix: `h-9 gap-3 px-3 rounded-md font-medium text-sidebar-foreground`, list `gap-0.5`.

#### SH-11 Nav hover state
- Category: wrong style/token. Severity: medium
- Visual: not visible (hover state not captured).
- Design: `bundle.css:199` `.ep-nav a:hover { background: var(--sidebar-accent) /* #e3e9f0 */ }` (text colour unchanged).
- App: `AppShell.tsx:29` `hover:bg-muted`.
- Fix: `hover:bg-sidebar-accent`.

#### SH-12 Nav active state: no left indicator bar, wrong fill and colour
- Category: wrong style/token. Severity: high
- Visual: confirmed (Main vs desktop-dashboard: app active fill is a pale blue #eaf1f6 with no inset bar and regular weight; design #e3e9f0 fill, 3px navy bar #1f3d63, semibold).
- Design: `bundle.css:200` `.ep-nav a[aria-current="page"] { background: var(--sidebar-accent) /* #e3e9f0 */; color: var(--sidebar-accent-foreground) /* #1f3d63 */; font-weight: 600; box-shadow: inset 3px 0 0 var(--sidebar-primary) /* #1f3d63 */ }`. Annotation: "active: accent fill + 3px inset bar". `canvas.json`: "Active: sidebar-accent fill, 3px navy inset bar, semibold."
- App: `AppShell.tsx:30` `activeProps={{ className: "bg-secondary text-secondary-foreground" }}`: no inset bar, `--secondary` fill, weight stays 500. (TanStack `Link` does set `aria-current="page"` when active, so the design selector can be targeted.)
- Fix: active classes `bg-sidebar-accent text-sidebar-accent-foreground font-semibold shadow-[inset_3px_0_0_var(--sidebar-primary)]`.

#### SH-13 Unread badge colour and size
- Category: wrong style/token. Severity: medium
- Visual: confirmed (Main vs state-dashboard-with-notifications: app badge is #0d5279 (primary) vs design #1e63a6 unread blue, 24x20px pill (8px side padding) vs 20x20, and it sits at the far right of a wider row, x=203-226 vs design x=195-214).
- Design: `<span class="ep-count" aria-label="3 unread">3</span>`; `bundle.css:55` `.ep-count { display:inline-flex; align-items:center; justify-content:center; min-width: 20px; height: 20px; padding: 0 6px; border-radius: 9999px; background: var(--unread) /* #1e63a6 */; color: #fff; font-size: 12px; font-weight: 600; tabular-nums }`, `margin-left: auto` in the nav (`bundle.css:201`). Hidden at 0 (annotation and `Dashboard-empty.dc.html`, where the Notifications item has no badge).
- App: `features/notifications/UnreadBadge.tsx:9` `rounded-full bg-primary px-2 py-0.5 text-xs font-semibold text-primary-foreground`: primary navy instead of the unread blue, 8px padding, no fixed 20px height/min-width. Hidden at 0: matches.
- Fix: `bg-unread`, `h-5 min-w-5 px-1.5 inline-flex items-center justify-center`, `ml-auto` in the link.

#### SH-14 "Coming soon" nav marker style and behaviour
- Category: wrong style/token. Severity: low (no item is currently `coming-soon`)
- Visual: not visible (no item is coming-soon in the app; Coming-soon design image only).
- Design: `Coming-soon.dc.html` `<li><a aria-disabled="true"><svg .../>Withdrawal plan<span class="soon">Soon</span></a></li>`; `bundle.css:202-203` `.soon { margin-left:auto; padding: 0 6px; border: 1px solid var(--border); border-radius: 4px; font-size: 11px; color: var(--muted-foreground); font-weight: 500 }`, `a[aria-disabled="true"] { color: var(--muted-foreground) }`. The item has no `href`.
- App: `AppShell.tsx:34` `<Badge variant="outline">Coming soon</Badge>` inside a working `Link`; `features/shell/nav.ts:7` documents that coming-soon items "open a placeholder page".
- Fix: text "Soon", 11px muted bordered pill, item rendered `aria-disabled` and muted.
- Spec conflict: `docs/specs/01-account-access.md:139` "Navigation placeholders. Visible, marked "coming soon" (D02)." and `:43` "screens that aren't built yet shown as clearly marked placeholders" (the design's item is not a link and the Coming-soon page is shown by a direct visit; owner to decide whether the item stays clickable).

### 2.5 Sidebar footer

#### SH-15 "Search symbols" entry missing from the sidebar footer
- Category: missing element. Severity: high
- Visual: confirmed (Main vs desktop-dashboard, Dashboard-empty vs empty-dashboard, Dashboard-loading vs state-loading-dashboard).
- Design: `Main.dc.html` (and Shell, empty, loading, stale) `<div class="foot"><ul class="ep-nav"><li><a href="#search"><svg class="ep-i"><circle cx="11" cy="11" r="8"/><path d="M21 21l-4.3-4.3"/></svg>Search symbols</a></li>...`. Styled like any nav item (SH-10..12). (`Coming-soon.dc.html`'s footer has only Log out: a build-order variant.)
- App: `AppShell.tsx:41-48` footer has the identifier and the Log out button only. The route `/symbols` exists (`router.tsx:95-99`).
- Fix: add a nav-styled `Link to="/symbols"` with the search icon as the first footer item; active state when on `/symbols`.

#### SH-16 Log out is an outline button instead of a nav item
- Category: wrong structure. Severity: high
- Visual: confirmed (Main vs desktop-dashboard: app Log out is a full-width bordered white button; design is an icon + text nav row).
- Design: `<li><a href="#logout"><svg class="ep-i"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/></svg>Log out</a></li>` inside the footer `ul.ep-nav`: same 36px nav row, icon + text, sidebar foreground, hover `--sidebar-accent`.
- App: `features/auth/LogOutButton.tsx:23-25` `<Button variant="outline" ...>Log out</Button>` (bordered, card-filled button), rendered at `AppShell.tsx:47`.
- Fix: render Log out as a nav-styled `<button type="button">` (same classes as nav links, log-out icon); keep the mutation logic and `disabled` while pending.

#### SH-17 Signed-in identifier shown in the footer
- Category: extra element. Severity: medium
- Visual: confirmed (Main vs desktop-dashboard: "owner@example.com" above Log out).
- Design: no artboard shows the account identifier; the footer is only Search symbols + Log out.
- App: `AppShell.tsx:42-46` renders `session.identifier` in a muted truncated `<p>`; `:14` queries `getSession` for it.
- Fix: remove the identifier line (and the session query if nothing else uses it).
- Spec conflict: `docs/specs/01-account-access.md:70` "`GET /auth/session`: current account identifier, for the shell."

#### SH-18 Footer rule and spacing
- Category: wrong style/token. Severity: low
- Visual: confirmed (Main vs desktop-dashboard).
- Design: `bundle.css:204` `.ep-sidebar .foot { margin-top: auto; border-top: 1px solid var(--sidebar-border); padding-top: 12px }`, footer list gap 2px. `canvas.json`: "Footer group (Search symbols, Log out) pinned to bottom above a 1px rule, 12px top padding."
- App: `AppShell.tsx:41` `flex flex-col gap-3 border-t pt-4` (16px top padding, 12px gap); pinned via `justify-between` on the aside.
- Fix: `mt-auto border-t border-sidebar-border pt-3`, list `gap-0.5`.

### 2.6 Content column

#### SH-19 Content column width and padding
- Category: wrong style/token. Severity: medium
- Visual: confirmed (Main vs desktop-dashboard: app content runs x=304 to 1392 (1152px column centred, 32px padding) vs design x=272 to 1408).
- Design: `bundle.css:206` `.ep-content { max-width: 1440px; margin: 0 auto; padding: 24px 32px 32px; display:flex; flex-direction:column; gap: 24px }`; annotation "Content column · max 1440px, centred · padding 24 top / 32 sides / 32 bottom · gap 24".
- App: `AppShell.tsx:50` `<main className="mx-auto w-full max-w-6xl p-8">` (max 1152px, 32px top); spacing below the header comes from `pb-6` on `PageHeader` and a separate `gap-6` wrapper in each page.
- Fix: `max-w-[1440px] px-8 pt-6 pb-8 flex flex-col gap-6`.

### 2.7 Page header (shared component)

#### SH-20 Page header alignment, height and title styles
- Category: wrong style/token. Severity: medium
- Visual: confirmed (Main vs desktop-dashboard: no meta line and no action in the app header; bottom alignment cannot be judged without an action).
- Design: `bundle.css:207-208` `.ep-pagehead { display:flex; align-items: flex-end; justify-content: space-between; gap: 16px; min-height: 64px }`, `.ep-h1 { font-size: 24px; line-height: 32px; font-weight: 600; letter-spacing: -.01em }`, `.meta { display:flex; gap: 8px; align-items:center; margin-top: 4px; color: muted; font-size: 13px }`. Annotation: "Page header · min 64px, bottom-aligned · h1 24/32 semibold · meta 13px muted, 4px below · at most one primary action".
- App: `features/shell/PageHeader.tsx:14-17` `flex items-start justify-between gap-4 pb-6`, no min height, `text-2xl font-semibold tracking-tight` (-0.025em), description `mt-1 text-sm` (14px) as a plain `<p>` (cannot hold meta items such as an ISIN or age badge).
- Fix: `items-end min-h-16`, h1 `tracking-[-0.01em]`, meta 13px flex row with 8px gap that accepts nodes.

#### SH-21 Breadcrumb slot missing from the page header
- Category: missing element. Severity: low
- Visual: not visible (Shell design image only; no app page with a crumb was captured).
- Design: `Shell.dc.html` `<div class="ep-crumbs"><a href="#wallet">Wallet</a><span>/</span><span>...</span></div>` above the h1 ("Breadcrumb (only below a nav item)"); `bundle.css:209` 13px muted, gap 6px, 4px below.
- App: `PageHeader.tsx:4-12` takes only `title`, `description`, `actions`.
- Fix: add an optional `crumbs` prop rendered as `.ep-crumbs`. (Used by pages under a nav item, e.g. a Symbol page; not by the Dashboard.)

### 2.8 Advice notice component (shared)

#### SH-22 Advice notice is plain text instead of the notice box
- Category: wrong style/token. Severity: medium
- Visual: confirmed (Main vs desktop-dashboard: app shows the notice as plain 14px grey text in three tiles; design is a 12px muted box with an info icon in the plan tile).
- Design: `<div class="ep-advice"><svg class="ep-i"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/></svg>Estimates based on historical prices, not investment advice.</div>`; `bundle.css:85-86` `.ep-advice { display:flex; gap: 8px; align-items:center; padding: 8px 12px; border-radius: 6px; background: var(--muted); color: var(--muted-foreground); font-size: 12px; line-height: 16px }`, icon 14px. Annotation: "inside the card that shows targets or plans, or at the page foot".
- App: `features/withdrawal/PlanBits.tsx:12-14` `<p className="text-sm text-muted-foreground">{ADVICE_NOTICE}</p>`: no box, no info icon, 14px.
- Fix: render the notice as the muted 12px box with the info icon (shared, so the Withdrawal plan page picks it up too).

### 2.9 Coming-soon page

#### SH-23 Coming-soon placeholder page does not exist
- Category: missing state. Severity: low (all nav items are `ready` today)
- Visual: not visible (Coming-soon design image only; the app has no such page).
- Design: `Coming-soon.dc.html`: page header `<h1 class="ep-h1">Withdrawal plan</h1><div class="meta">Not built yet.</div>`, then `<section class="ep-card"><div class="ep-empty"><div class="ic">` (40px muted rounded icon tile with the item's nav icon) `<h2 class="ep-h2">Coming soon</h2><p>This screen arrives in a later release. Everything you have entered so far is kept.</p>` and an outline button `Back to Dashboard` linking to the Dashboard.
- App: no placeholder component or route; `nav.ts:7` comment refers to "a placeholder page" but `router.tsx` has none, and there is no catch-all route.
- Fix: add a `ComingSoonPage` (title from the nav item, meta "Not built yet.", `ep-empty` card) used by any `coming-soon` nav item's route.

### 2.10 Phone width

#### SH-24 Narrow-width behaviour
- Category: wrong structure. Severity: low
- Visual: corrected — phone-dashboard (390px viewport) shows the page overflowing to 639px wide: the 256px aside stays, the 3-column grid squeezes each tile to about 35px, and tile text, badges and Record sale buttons overlap neighbouring tiles. Worse than "squeezed"; severity kept low because the design and D02 are desktop-only, but the same code (no breakpoints, `grid-cols-3`) breaks any window narrower than about 1000px.
- Design: every artboard's root is `display:flex; flex-wrap: wrap` with the sidebar `flex: 0 0 240px` and main `flex: 999 1 560px; min-width: 0`, so below ~800px the main column wraps under the sidebar instead of being squeezed. No dedicated phone artboard.
- App: `AppShell.tsx:16` `flex min-h-screen` without wrap; `main` has no min width, so it shrinks beside a fixed 256px aside; the Dashboard grid is a fixed `grid-cols-3` (`DashboardPage.tsx:142`) with no breakpoints, so at 390px the page overflows horizontally and tile contents overlap (phone-dashboard).
- Fix: optional; `flex-wrap` + `basis-[560px] grow-[999]` on main if narrow windows matter.
- Spec conflict: `docs/specs/D02-shell-dashboard-settings.md:69` "Out of scope ... Phone layouts." and `:39` "desktop-only" (so this is low priority).

---

## 3. Dashboard

### 3.1 Page header

#### DB-01 Dashboard meta line missing
- Category: missing element. Severity: medium
- Visual: confirmed (Main vs desktop-dashboard, Dashboard-empty vs empty-dashboard, Dashboard-loading vs state-loading-dashboard).
- Design: `Main.dc.html` `<h1 class="ep-h1">Dashboard</h1><div class="meta">What to do this month, at a glance.</div>` (same in empty, loading, stale).
- App: `features/dashboard/DashboardPage.tsx:138` `<PageHeader title="Dashboard" />`, no description.
- Fix: pass `description="What to do this month, at a glance."`.

#### DB-02 "Search symbols" header action missing
- Category: missing element. Severity: high
- Visual: confirmed (Main vs desktop-dashboard, Dashboard-empty vs empty-dashboard, Dashboard-loading vs state-loading-dashboard).
- Design: `<a class="ep-btn ep-btn-outline" href="#search"><svg class="ep-i"><circle cx="11" cy="11" r="8"/><path d="M21 21l-4.3-4.3"/></svg>Search symbols</a>` at the right of the page header (all four Dashboard artboards). `.ep-btn-outline` = card fill, `--input` (#8b96a3) border, shadow-xs, 36px high, 16px padding, 500 weight (`bundle.css:33,36`).
- App: no header action (`DashboardPage.tsx:138`); the entry point is a separate "Symbols" tile instead (DB-05).
- Fix: `actions={<Button variant="outline" asChild><Link to="/symbols"><Search/>Search symbols</Link></Button>}`.

### 3.2 Grid and arrangement

#### DB-03 Grid structure: 12 columns, 4+4+4 then 7+5, 16px gap
- Category: wrong structure. Severity: high
- Visual: confirmed (Main vs desktop-dashboard: app 3x2 equal tiles, plan in row 1 col 3, labels row 2 col 1, gap 24px; design 4/4/4 then 7/5, gap 16px).
- Design: `Main.dc.html` `<div class="ep-grid">` = `grid-template-columns: repeat(12, minmax(0,1fr)); gap: 16px` (`bundle.css:210`). Order and spans:
  1. Portfolio value `span-4`
  2. Yearly progress `span-4`
  3. Unread notifications `span-4`
  4. This month's plan `span-7`
  5. Valuation labels `span-5`
  Row 1 = three equal tiles; row 2 = plan (wide) + labels. `canvas.json`: "Dashboard: 12-col grid, 16px gap."
- App: `DashboardPage.tsx:142` `grid grid-cols-3 gap-6` (3 equal columns, 24px gap); order from `features/dashboard/tiles.ts:28-40`: Portfolio value (10), Yearly progress (12), This month's plan (14), Valuation labels (20), Unread notifications (50), Symbols (60): six equal tiles in two rows of three.
- Fix: 12-column grid with `gap-4`; give `DashboardTile` a `span` (4/4/4/7/5); orders PV, YP, Unread, Plan, Labels.

#### DB-04 Tiles not stretched / footers not pinned
- Category: wrong structure. Severity: low
- Visual: confirmed (Main vs desktop-dashboard: design PV/YP footers and "All notifications" sit on one baseline at the bottom; app "Open Wallet" floats under the badge with empty space below).
- Design: tiles are flex columns and the last row uses `margin-top: auto` (PV and YP footers, "All notifications" link, plan advice notice, labels help text), so footers line up at the bottom of equal-height rows.
- App: tile content is a plain `flex flex-col gap-3` inside `CardContent` (`DashboardPage.tsx:111`), nothing pinned.
- Fix: make the card body `flex-1 flex flex-col` and give footers `mt-auto`.

#### DB-05 Extra "Symbols" tile
- Category: extra element. Severity: high
- Visual: confirmed (Main vs desktop-dashboard, Dashboard-empty vs empty-dashboard, Dashboard-loading vs state-loading-dashboard; in the loading shot the Symbols tile is the only one with content).
- Design: five tiles only; the Symbols entry point is the header button (DB-02) and the sidebar footer item (SH-15).
- App: `tiles.ts:39` `{ id: "symbols", order: 60, title: "Symbols", component: SymbolsTile }`; `features/marketdata/SymbolsTile.tsx:6-15` ("Find an ETF listing and add it to track its prices." + "Search symbols" link).
- Fix: remove the Symbols tile from `dashboardTiles` (the component can go).

### 3.3 Tile card frame (all tiles)

#### DB-06 Card radius, padding, title row
- Category: wrong style/token. Severity: medium
- Visual: confirmed (Main vs desktop-dashboard: app cards have visibly larger corner radius, 24px padding and 16px foreground titles; design 13px muted labels with right-side items).
- Design: `.ep-card` radius 8px, 1px `--border`, `--shadow-sm` (`bundle.css:28`); KPI tiles `.ep-kpi { padding: 20px; display:flex; flex-direction:column; gap: 8px }` (`:146`); plan/notifications cards inline `padding: 20px; gap: 12px`, labels `gap: 8px`. Titles: for Portfolio value, Yearly progress and Unread notifications the title is the KPI label `.ep-kpi-label { font-size: 13px; font-weight: 500; color: muted; display:flex; justify-content: space-between; align-items:center; gap: 8px }` (`:147`) holding the `<h2>` plus a right-side item (age badge / year / count). For plan and labels the title is `<h2 class="ep-h3">` (14px/20px, 600) in a `space-between` row with a right-side link/caption.
- App: shadcn `Card` `rounded-xl` (12px) `py-6 gap-4` with `CardHeader px-6` / `CardContent px-6` (24px) (`components/ui/card.tsx:9,21,44`); `CardTitle` `leading-none font-semibold` in foreground colour at 16px; the title has no right-side slot (`DashboardPage.tsx:107-110`).
- Fix: let each tile render its own header row (title + right slot) inside a 20px-padded `rounded-lg` card; KPI tiles use the 13px muted 500 label style, plan/labels use 14px semibold.

### 3.4 Portfolio value tile (`features/wallet/PortfolioValueTile.tsx`)

#### DB-07 "Prices as of" badge: wrong position, format and look
- Category: wrong structure. Severity: high
- Visual: corrected — the badge does render in the app screenshots ("Prices as of 28 nov 2026, 17:06 · just now" / "· 2 min old"), so the owner's "missing" report is not reproduced here; position (under the figures), year, age suffix, white fill with border and no clock icon are confirmed (Main vs desktop-dashboard). The suffix wording is relative ("just now", "2 min old"), not only "N h old".
- Design: `Main.dc.html` in the label row, right side: `<span class="ep-age"><svg class="ep-i"><circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/></svg>Prices as of 21 nov, 18:35</span>`; `bundle.css:72-73` `.ep-age { inline-flex; gap: 6px; height: 24px; padding: 0 8px; border-radius: 4px; font-size: 12px; font-weight: 500; color: muted; background: var(--muted); border: 1px solid var(--border) }`, clock icon 13px. Text: date without year, time, no age suffix.
- App: `PortfolioValueTile.tsx:43-47` `<DataAgeBadge>` placed below the figures; `components/DataAgeBadge.tsx:23-24,49-51` renders `Prices as of 28 nov 2026, 17:06 · just now` / `· 2 min old` (year included, relative age suffix), no clock icon, white fill with a 1px border (no muted fill), `rounded-md` (6px). When `prices_as_of` is null it shows "No price yet". (The owner reports the box as missing; the screenshots show it rendering, below the figures, so it is mis-placed and mis-styled rather than absent.)
- Fix: move the badge into the title row (right), clock icon, muted fill, "Prices as of d mmm, HH:MM". `DataAgeBadge` is shared with D04 screens; add a compact variant rather than change it everywhere.
- Data: `HoldingsResponse.prices_as_of`, `data_age_seconds` exist.

#### DB-08 Unrealized gain: wrong layout, no gain/loss colour, wrong percent precision
- Category: wrong style/token. Severity: high
- Visual: confirmed (Main vs desktop-dashboard: "Unrealized € +90.731,80 +378,05%": label first, sign after €, two decimals, no green).
- Design: `<div class="ep-kpi-sub"><span class="gain num">+€&nbsp;23.874,12</span><span class="gain num">+15,1%</span><span>unrealized</span></div>`: amount and percent in `--gain` (#157a3e; `.loss` #b1361e for negatives, `bundle.css:20-21`), the word "unrealized" after them in muted; row 13px/18px, gap 12px. Percent has one decimal.
- App: `PortfolioValueTile.tsx:30-39` `<p className="tabular-nums"><span className="text-muted-foreground">Unrealized </span>{formatSignedMoney(...)} <span>{formatSignedPercent(...)}</span></p>`: label first ("Unrealized"), figures in foreground colour (no green/red), 14px; `formatSignedPercent` (`lib/format.ts:81-90`) gives two decimals ("+15,10%"), and `formatSignedMoney` puts the sign after the symbol per nl-NL ("€ +23.874,12"; design "+€ 23.874,12").
- Fix: three spans: amount, percent (one decimal), "unrealized"; class `text-gain`/`text-loss` by sign; 13px muted row with 12px gap.
- Note: the design shows no realized figure on this tile (only unrealized); the app also shows none. `HoldingsTotalsResponse.realized_gain` exists if wanted.

#### DB-09 Total value typography
- Category: wrong style/token. Severity: low
- Visual: confirmed (Main vs desktop-dashboard).
- Design: `.ep-kpi-value { font-size: 28px; line-height: 36px; font-weight: 600; letter-spacing: -.01em }` (`bundle.css:148`), value `€ 182.410,37`.
- App: `PortfolioValueTile.tsx:29` `text-2xl font-semibold tabular-nums` (24px/32px).
- Fix: `text-[28px] leading-9 tracking-[-0.01em]`.

#### DB-10 Footer row "N ETFs · View wallet" missing; link copy differs
- Category: missing element. Severity: medium
- Visual: confirmed (Main vs desktop-dashboard).
- Design: `<div class="ep-kpi-sub" style="margin-top: auto; padding-top: 8px; border-top: 1px solid var(--border)"><span>4 ETFs</span><a href="#wallet">View wallet</a></div>`.
- App: `PortfolioValueTile.tsx:48-50` a bare `Open Wallet` link with `font-medium ... hover:underline`; no ETF count, no top rule.
- Fix: bordered footer row with "{n} ETFs" and a "View wallet" link.
- Data: count = holdings rows with shares > 0 (`HoldingsResponse.rows[].shares`; the app already filters this way in `features/wallet/useRefreshQuotesOnOpen.ts:29`). If the owner wants no counting in the UI: needs backend `HoldingsResponse.held_count` (portfolio).

#### DB-11 Extra "incomplete total" line
- Category: extra element. Severity: low
- Visual: not visible (all held Symbols are priced in the app shots).
- Design: no such line in any artboard.
- App: `PortfolioValueTile.tsx:40-42` `This total does not include Symbols without a price.` in `text-amber-900`.
- Fix: keep only if the owner wants it; otherwise drop, or show it as an `ep-age-stale`-style badge. Uses a raw amber colour instead of `--status-warning-text`.

### 3.5 Yearly progress tile (`features/withdrawal/PlanTiles.tsx:91-122`)

#### DB-12 Year missing from the title row
- Category: missing element. Severity: medium
- Visual: confirmed (Main vs desktop-dashboard, Dashboard-empty vs empty-dashboard, Dashboard-loading vs state-loading-dashboard).
- Design: `<div class="ep-kpi-label"><h2>Yearly progress</h2><span class="ep-small">2026</span></div>` (13px, right-aligned). Also in empty and loading states.
- App: title only (`DashboardPage.tsx:109` via `tiles.ts:30`).
- Fix: render `plan.year` at the right of the title row. Data: `PlanResponse.year` exists.

#### DB-13 Main figure: split value and "of target"
- Category: wrong structure. Severity: high
- Visual: confirmed (Main vs desktop-dashboard: "Withdrawn € 0,00 of € 24.000,00" in one 20px semibold run that wraps onto two lines in the narrow tile).
- Design: `<div class="ep-kpi-value">€&nbsp;14.200,00 <span class="ep-small ep-muted" style="font-weight: 400">of €&nbsp;24.000,00</span></div>`: withdrawn amount at 28px/600, then "of € 24.000,00" at 13px muted regular. No "Withdrawn" word in the figure.
- App: `PlanTiles.tsx:100-102` `<p className="text-xl font-semibold tabular-nums"><WithdrawnOfTarget .../></p>` → "Withdrawn € 14.200,00 of € 24.000,00" all in 20px semibold (`PlanBits.tsx:28`).
- Fix: amount in the KPI value style, then a small muted "of {target}" span. Keep `WithdrawnOfTarget` for the plan page if it uses it.

#### DB-14 Progress bar: native `<progress>`, no projected segment
- Category: wrong style/token. Severity: high
- Visual: corrected — the native bar is worse than "browser default": it renders as a square-ended solid green #008000 fill on a mid-grey #808080 track (state-dashboard-after-sale), and as a solid grey bar at 0 (desktop-dashboard); design is an 8px fully rounded muted track with a navy fill and hatched projected segment (Main). Severity stays high.
- Design: `<div class="ep-progress" role="progressbar" aria-label="Withdrawn this year" aria-valuenow="59" aria-valuemin="0" aria-valuemax="100"><i style="width: 59%"></i><em style="left: 59%; width: 36.4%"></em></div>`; `bundle.css:152-154` track 8px high, `border-radius: 9999px`, `background: var(--muted)`, `border: 1px solid var(--border)`; `<i>` fill `var(--primary)` rounded, width = withdrawn share; `<em>` hatched `repeating-linear-gradient(135deg, var(--chart-zoom) 0 3px, transparent 3px 6px)` from the withdrawn end to the projected year-end share (59% + 36.4% = 95.4% = 22.900/24.000).
- App: `PlanTiles.tsx:103-110` `<progress aria-label="Progress towards the yearly target" className="h-2 w-full" max={1} value=...>`: unstyled native element, which renders as a square-ended green (#008000) fill on a mid-grey (#808080) track; no projected segment, different accessible name.
- Fix: custom div bar with primary fill and hatched projected segment; `role="progressbar"`, `aria-label="Withdrawn this year"`, values 0-100.
- Needs backend: the projected share of the target is not in the API (`PlanSummary` has `progress` for withdrawn only, plus `projected_year_end`, `shortfall`, `target`). Add `PlanSummary.projected_progress` (withdrawal) so the UI does not divide money.

#### DB-15 Sub row "Withdrawn N%" + "Projected year-end" layout
- Category: wrong structure. Severity: medium
- Visual: confirmed (Main vs desktop-dashboard).
- Design: `<div class="ep-kpi-sub" style="justify-content: space-between"><span>Withdrawn 59%</span><span>Projected year-end <b class="num" style="color: var(--foreground); font-weight: 500">€&nbsp;22.900,00</b></span></div>`: one 13px muted row, percent left (integer), projection right with the amount in foreground 500.
- App: `PlanTiles.tsx:111-116` only "Projected year-end {amount}" on its own 14px line (amount `text-foreground`, weight 400); no withdrawn percentage.
- Fix: one space-between row; left "Withdrawn {progress as %}", right the projection with a 500-weight amount.
- Data: `PlanSummary.progress` exists (fraction string). Design shows a whole percent ("59%"); the app's `formatRatio` gives one decimal ("59,2%"): pick a whole-percent formatter.

#### DB-16 Shortfall footer missing
- Category: missing element. Severity: high
- Visual: confirmed (Main vs desktop-dashboard).
- Design: `<div class="ep-kpi-sub" style="margin-top: auto; padding-top: 8px; border-top: 1px solid var(--border)"><span>€&nbsp;1.100,00 below target by year-end. The target is soft; no catch-up.</span></div>`.
- App: absent.
- Fix: bordered footer "{shortfall} below target by year-end. The target is soft; no catch-up." Data: `PlanSummary.shortfall` exists. Wording when the shortfall is 0 is not designed (see "Could not verify").

#### DB-17 Extra advice notice in the yearly progress tile
- Category: extra element. Severity: medium
- Visual: confirmed (Main vs desktop-dashboard, also Dashboard-empty vs empty-dashboard).
- Design: no advice notice in the Yearly progress tile (`Main.dc.html`, stale, loading); the dashboard's only advice notice is in This month's plan.
- App: `PlanTiles.tsx:119` `<AdviceNotice />`.
- Fix: remove it from the Yearly progress tile.
- Spec conflict: `docs/specs/10-withdrawal-plan.md:127` "The F35 notice is shown on the plan and on the Dashboard tiles." and `:63` "I want the advice notice on the plan and on the Dashboard tiles".

#### DB-18 No-target state
- Category: wrong copy. Severity: medium
- Visual: confirmed (Dashboard-empty vs empty-dashboard).
- Design: `Dashboard-empty.dc.html`: title row with "2026", then `<p style="margin: 0; font-weight: 500">No yearly target set</p>`, `<div class="ep-kpi-sub"><span>The plan needs a yearly target to suggest monthly sales.</span></div>`, and pinned at the bottom `<a class="ep-btn ep-btn-outline ep-btn-sm" href="Settings-withdrawal.dc.html">Set your yearly target</a>` (32px, 13px outline button).
- App: `PlanTiles.tsx:19-31,96-97` `<p className="text-sm"><Link ...>Set your yearly target</Link> to get a plan.</p>` (inline link sentence), plus the advice notice.
- Fix: heading line, explanatory sub line, small outline button linking to Settings > Withdrawal (`SETTINGS_LINK` already targets it).

### 3.6 Unread notifications tile (`features/notifications/UnreadNotificationsTile.tsx`)

#### DB-19 Count shown as a big "N unread" figure instead of a count pill in the title row
- Category: wrong structure. Severity: high
- Visual: confirmed (Main vs state-dashboard-with-notifications: app shows a large "3 unread" figure under the 16px title and no count pill in the title row).
- Design: `<div class="ep-kpi-label"><h2>Unread notifications</h2><span class="ep-count" aria-label="3 unread">3</span></div>`: the count is the 20px blue `.ep-count` pill at the right of the title row; no large figure.
- App: `UnreadNotificationsTile.tsx:21` `<p className="text-2xl font-semibold">{count} unread</p>`.
- Fix: drop the big figure; render the count pill (same style as SH-13) in the title row.

#### DB-20 Notification items: missing unread dot, message and relative time
- Category: missing element. Severity: high
- Visual: corrected — confirmed no dot, no message line and no relative time (Main vs state-dashboard-with-notifications); the item titles are teal, 500-weight links that are not underlined at rest (underline on hover only), not "underlined links". Items stack at 8px with 14px text vs design 13px items, 10px apart.
- Design: `<ul style="gap: 10px">` of `<li style="display: grid; grid-template-columns: 8px 1fr auto; gap: 8px; align-items: start"><span class="ep-dot" style="margin-top: 6px"></span><div class="ep-small"><b style="font-weight: 600; display: block">Limit price reached</b><span class="ep-muted">Example Tech Sector UCITS ETF reached this month's limit price €&nbsp;61,20</span></div><span class="ep-small ep-muted" style="white-space: nowrap">2 h ago</span></li>`: 8px `--unread` dot, bold 13px title, muted message line, relative time on the right ("2 h ago", "5 h ago", "yesterday", "10 min ago").
- App: `UnreadNotificationsTile.tsx:22-37` each item is only the title, rendered as a primary-coloured, 500-weight link (underlined on hover only) when it has a target; no dot, no message, no time.
- Fix: three-column grid item: dot, title (600) + muted message, relative time. Data: `NotificationView.title`, `message`, `created_at` all exist (relative time is presentation). Whether the item itself links (design: not a link) is a choice: the design has no per-item link.

#### DB-21 "All notifications" link style
- Category: wrong style/token. Severity: low
- Visual: confirmed (Main vs state-dashboard-with-notifications: "All notifications" is a 14px 500-weight teal link, not underlined, sitting right under the list with empty space below rather than pinned to the tile bottom; see also DB-45V).
- Design: `<a href="#notifications" class="ep-small" style="margin-top: auto">All notifications</a>`: 13px, default link colour `--primary`, pinned to the bottom.
- App: `UnreadNotificationsTile.tsx:38-40` `font-medium text-primary underline-offset-4 hover:underline` at 14px, not pinned.
- Fix: 13px regular link with `mt-auto`.

#### DB-22 Empty state copy
- Category: wrong copy. Severity: medium
- Visual: confirmed (Dashboard-empty vs empty-dashboard; also shown in desktop-dashboard).
- Design: `Dashboard-empty.dc.html` `<p style="margin: 0; font-weight: 500">No notifications</p><div class="ep-kpi-sub"><span>Limit prices reached, label changes and failed updates show up here.</span></div>`, no count pill.
- App: `UnreadNotificationsTile.tsx:18` `<p className="text-sm text-muted-foreground">No unread notifications</p>` only.
- Fix: 500-weight "No notifications" plus the muted explanatory line. (Design wording is "No notifications" even though the tile counts unread ones.)

### 3.7 This month's plan tile (`features/withdrawal/PlanTiles.tsx:42-88`, `PlanBits.tsx`)

#### DB-23 Title row: month suffix and "Open withdrawal plan" link missing
- Category: missing element. Severity: high
- Visual: confirmed (Main vs desktop-dashboard).
- Design: `<div class="ep-row" style="justify-content: space-between; align-items: baseline"><h2 class="ep-h3">This month's plan <span class="ep-muted" style="font-weight: 400">· nov 2026</span></h2><a href="#plan" class="ep-small">Open withdrawal plan</a></div>`.
- App: title from `tiles.ts:31` only ("This month's plan", 16px via `CardTitle`); no month, no link to the plan page.
- Fix: 14px semibold title with muted "· {mmm yyyy}", and a 13px "Open withdrawal plan" link to `/withdrawal-plan` at the right. Data: `PlanResponse.plan_month` ("2026-11") and `year` exist.

#### DB-24 Suggested amount: caption and "≈" missing, extra withdrawn line
- Category: wrong structure. Severity: high
- Visual: confirmed (Main vs desktop-dashboard and state-dashboard-after-sale: bare "€ 18.000,00" then "Withdrawn ..., still to sell ...").
- Design: `<div class="ep-row" style="gap: 8px; align-items: baseline"><span class="ep-caption">Suggested amount</span><span class="num" style="font-size: 20px; line-height: 28px; font-weight: 600">≈ €&nbsp;1.976,40</span></div>` (caption 12px/500, letter-spacing .02em, muted). Nothing else between the amount and the sale rows.
- App: `PlanTiles.tsx:58-64` `<p className="text-xl font-semibold tabular-nums">{formatMoney(month.amount)}</p>` (no caption, no "≈") and an extra muted line `Withdrawn {withdrawn}, still to sell {still_to_sell}`.
- Fix: caption "Suggested amount" + "≈ {amount}" in one baseline row; drop the "Withdrawn ..., still to sell ..." line (not in the design).

#### DB-25 Sale line wording and layout
- Category: wrong copy. Severity: high
- Visual: confirmed (Main vs desktop-dashboard: one run "Fake Growth Fund 200 shares, limit € 54,64 (≈ € 10.928,00)" that wraps to three lines in the 1/3-width tile, no row rules). With DB-03 fixed the tile is 7/12 wide, but the copy and two-line layout still differ.
- Design: each sale is `<div class="ep-row" style="justify-content: space-between; flex-wrap: nowrap; border-top: 1px solid var(--border); padding-top: 12px"><div style="min-width: 0"><b style="font-weight: 500">Sell 12 shares of Example S&amp;P 500 UCITS ETF (Acc)</b><div class="ep-small ep-muted">at limit <b class="num" style="color: var(--foreground); font-weight: 600">€&nbsp;98,40</b> · ≈ €&nbsp;1.180,80</div></div><button ...>Record sale</button></div>`: two lines ("Sell N shares of {name}" 500; then 13px muted "at limit {price}" with the price in foreground 600, "· ≈ {amount}"), a 1px top rule and 12px padding above every row.
- App: `PlanBits.tsx:45-56` one line `<span className="font-medium">{name}</span> {shares} shares, limit {price} (≈ {amount})`, no rule, rows in a `<ul className="gap-2">` (`PlanTiles.tsx:66-72`).
- Fix: two-line layout with the design's copy and a top border per row. `SaleLine` is shared with the Withdrawal plan page; check D09 before changing it there (add a tile variant if they differ).

#### DB-26 Record sale buttons: all primary, no check icon
- Category: wrong style/token. Severity: medium
- Visual: confirmed (Main vs desktop-dashboard: both buttons solid primary, no check icon).
- Design: first sale `<button class="ep-btn ep-btn-default"><svg class="ep-i"><path d="M20 6L9 17l-5-5"/></svg>Record sale</button>` (primary, check icon); following sales `<button class="ep-btn ep-btn-outline">Record sale</button>` (outline, no icon).
- App: `PlanBits.tsx:53-55` every row `<Button>` default primary, no icon.
- Fix: first sale primary with the check icon, others outline.

#### DB-27 Advice notice style in the plan tile
- Category: wrong style/token. Severity: medium
- Visual: confirmed (Main vs desktop-dashboard).
- Design: `<div class="ep-advice" style="margin-top: auto">` (see SH-22): muted box with info icon, pinned to the bottom.
- App: `PlanTiles.tsx:76` `<AdviceNotice />` as plain 14px muted text.
- Fix: covered by SH-22 plus `mt-auto`.

#### DB-28 Plan tile empty/no-target state copy
- Category: wrong copy. Severity: medium
- Visual: confirmed (Dashboard-empty vs empty-dashboard: app shows "Set your yearly target to get a plan." plus the advice notice).
- Design: `Dashboard-empty.dc.html` `<h2 class="ep-h3">This month's plan</h2><p class="ep-small ep-muted" style="margin: 0">A plan appears once you hold ETFs and have set a yearly target.</p>` (no advice notice, no link).
- App: `PlanTiles.tsx:52-55` no target → `SetTarget` ("Set your yearly target to get a plan." with link); no current month → "No plan for this month."; the advice notice always shows (`:76`).
- Fix: use the design copy for the no-target / no-holdings case and hide the advice notice there. "No plan for this month" and `NothingToSell` are not designed (see "Could not verify").

### 3.8 Valuation labels tile (`features/valuation/LabelsTile.tsx`)

#### DB-29 Title row caption "Score −100 to +100" missing
- Category: missing element. Severity: medium
- Visual: confirmed (Main vs desktop-dashboard, Dashboard-loading vs state-loading-dashboard).
- Design: `<div class="ep-row" style="justify-content: space-between; align-items: baseline"><h2 id="t-val" class="ep-h3">Valuation labels</h2><span class="ep-caption">Score −100 to +100</span></div>` (also in loading and stale).
- App: title only (`tiles.ts:32`, `DashboardPage.tsx:109`).
- Fix: add the 12px/500 muted caption at the right of the title row.

#### DB-30 Rows: list of row-links instead of a table with name links
- Category: wrong structure. Severity: high
- Visual: confirmed (Main vs desktop-dashboard: no row separators, names indented 4px vs 12px, rows about 38px with no rules).
- Design: `<table class="ep-table" style="table-layout: auto">` with a visually hidden `<caption>Current valuation label and score per held ETF</caption>`, rows `<tr><td class="wrap"><a href="#symbol">Example S&amp;P 500 UCITS ETF (Acc)</a></td><td class="r"><span class="ep-val ep-val-over">Overpriced <span class="score">+47</span></span></td></tr>`; `bundle.css:126-129,274-276`: 13px/18px, 40px rows, 12px cell padding, 1px bottom border (none on the last row), row hover `--accent`; name link in foreground colour, no underline, underline on hover; name cell wraps; badge cell right-aligned.
- App: `LabelsTile.tsx:24-40` `<ul className="gap-1">` of whole-row `<Link>`s `flex justify-between gap-3 rounded px-1 py-1 hover:bg-muted`, name `font-medium` 14px, no separators, no fixed row height.
- Fix: render a `<table>` with the hidden caption, 40px bordered rows, name as the link, badge right-aligned.

#### DB-31 Label badge style: outline instead of subtle fill + shape marker; score outside the badge
- Category: wrong style/token. Severity: high
- Visual: confirmed (Main vs desktop-dashboard: white badges with coloured outline, 14px, score as separate grey text outside; design subtle fill, shape marker, score inside).
- Design: `<span class="ep-val ep-val-over">Overpriced <span class="score">+47</span></span>`; `bundle.css:59-67` `.ep-val { inline-flex; gap: 6px; height: 24px; padding: 0 8px; border-radius: 4px; font-size: 13px; font-weight: 500 }` with a `::before` 8px marker: overpriced = green filled diamond (rotated square) on `--valuation-overpriced-subtle` fill and `-text` colour; on price = grey filled circle on on-price subtle; underpriced = blue 2px ring on underpriced subtle; no border. The score sits inside the badge at weight 400, opacity .9, with true minus "−41".
- App: `features/valuation/ValuationLabelBadge.tsx:24-26` `inline-flex rounded-md border px-2 py-0.5 text-sm font-medium` with `border-label-* text-label-*` (outlined, no fill, no marker, 14px); `LabelsTile.tsx:33-36` score in a separate muted span outside the badge.
- Fix: rebuild `ValuationLabelBadge` as the `.ep-val` badge (subtle fill, text colour, shape marker, optional `score` prop rendered inside). It is shared with D08 screens, so the change carries over (intended, as the design system defines one badge).

#### DB-32 Footnote is the advice notice instead of the window/period help text
- Category: wrong copy. Severity: high
- Visual: confirmed (Main vs desktop-dashboard).
- Design: `<p class="ep-help" style="margin-top: auto">For a 1-month sell window (1Y analysis period). Open an ETF for its targets and models.</p>` (12px/16px muted). No advice notice in this tile.
- App: `LabelsTile.tsx:41` `<p className="text-muted-foreground">{ADVICE_NOTICE}</p>` ("Estimates based on historical prices, not investment advice.", 14px).
- Fix: replace with the design's help text, 12px, pinned bottom.
- Data: the period is per label (`LabelResponse.period`, e.g. "1Y"); the 1-month window is fixed by `docs/specs/08-valuation-projections.md:159` ("Dashboard labels tile uses the period suggested for a 1-month window") but is not in the API. Copy can hard-code "1-month"; if the period differs between labels the sentence needs a rule (not designed). Optional needs backend: expose the board's window on `GET /valuation/labels` (valuation).
- Spec conflict: `docs/specs/10-withdrawal-plan.md:127` "The F35 notice is shown on the plan and on the Dashboard tiles." (and `docs/specs/08-valuation-projections.md:20` notice on the Symbol screen).

#### DB-33 Rows cover every added Symbol instead of held ETFs
- Category: needs backend. Severity: medium
- Visual: not visible (whether listed Symbols are held cannot be read from the images).
- Design: caption "Current valuation label and score per held ETF"; empty state "Each ETF you hold gets a label"; D02 spec line 22 "one row per held ETF".
- App: `LabelsTile.tsx:12-17` lists every item of `GET /valuation/labels` ("A Symbol without a score has no entry"), i.e. every added Symbol with a score, held or not.
- Fix: show only held Symbols. Needs backend (or a frontend filter by `HoldingsResponse.rows` with shares > 0): a `held` filter is not part of `listLabels` (params are `cursor`, `limit` only). Owner (valuation board) vs. portfolio (holdings): the filter would need portfolio data, so either the frontend joins two responses or a dashboard read model is added.
- Spec conflict: `docs/specs/08-valuation-projections.md:166` "Labels cover every added symbol." and `:92` "A labels tile, one row per symbol." (D02 `:22` agrees with the design: "one row per held ETF").

#### DB-34 Empty state copy
- Category: wrong copy. Severity: medium
- Visual: confirmed (Dashboard-empty vs empty-dashboard).
- Design: `Dashboard-empty.dc.html` `<h2 class="ep-h3">Valuation labels</h2><p class="ep-small ep-muted" style="margin: 0">Each ETF you hold gets a label: overpriced, on price or underpriced.</p>`.
- App: `LabelsTile.tsx:21` `No valuation labels yet.` (14px).
- Fix: use the design copy at 13px.

### 3.9 System status

#### DB-35 Extra "System status: Backend ready" line under the grid
- Category: extra element. Severity: medium
- Visual: confirmed (Main vs desktop-dashboard, Dashboard-empty vs empty-dashboard; in Dashboard-loading vs state-loading-dashboard it reads "Checking backend…").
- Design: no Dashboard or shell artboard shows a backend/system status.
- App: `DashboardPage.tsx:149-151` `System status: <BackendStatus />` (badge "Backend ready" / "Checking backend…" / "Backend unreachable" / "Database unavailable", `features/system/BackendStatus.tsx:8-33`).
- Fix: remove from the Dashboard (or move to a place the owner picks).
- Spec conflict: `docs/specs/00a-walking-skeleton.md:42` "I want the SPA shell to show whether the backend is ready" and `:109` "The SPA shell, using the generated client, shows that the backend is ready." (also a Playwright smoke may rely on it: not checked).

### 3.10 First-run (empty) state

#### DB-36 First-run card: structure, copy and buttons
- Category: wrong structure. Severity: high
- Visual: confirmed (Dashboard-empty vs empty-dashboard: app card is left-aligned title + two link sentences above the grid; design centred icon tile, h2, paragraph, two buttons).
- Design: `Dashboard-empty.dc.html` first grid item `<section class="ep-card span-12"><div class="ep-empty" style="padding: 40px 24px">`: centred column, gap 12px; `<div class="ic">` 40x40 muted rounded tile with the wallet icon (`bundle.css:163`); `<h2 class="ep-h2">No transactions yet</h2>` (18px/28px 600); `<p>Import your history from DEGIRO or Interactive Brokers, or add a transaction by hand. Your holdings, value and labels appear here once there is something to show.</p>` (muted, max 420px); buttons row centred: `<a class="ep-btn ep-btn-default" href="#import"><svg upload/>Import from DEGIRO or IBKR</a>` and `<a class="ep-btn ep-btn-outline" href="#wallet"><svg><path d="M12 5v14M5 12h14"/></svg>Add a transaction</a>`.
- App: `DashboardPage.tsx:19-54` `Card` with title "Nothing to show yet" and two sentences of inline links: "Import your transactions from DEGIRO or IBKR, or Add a transaction by hand." and "Settings: set your yearly target." No icon, no buttons; it sits above the grid in a separate wrapper (`:139-140`), left-aligned.
- Fix: full-width `ep-empty` card inside the grid (span 12) with icon tile, h2, paragraph, primary Import button and outline Add button; drop the Settings sentence (the yearly-target prompt lives in the Yearly progress tile, DB-18).

#### DB-37 First-run trigger differs
- Category: wrong structure. Severity: medium
- Visual: not visible (the app empty shot has no unread notification or target, so the card shows as designed there).
- Design: the empty artboard is "first run (empty)": "No transactions yet". Tiles still render their own empty states below the card.
- App: `DashboardPage.tsx:135` shows `FirstRun` when every tile reported `onHasData(false)`; the Symbols tile always reports false (`SymbolsTile.tsx:7`), and the yearly target/unread/labels tiles feed the same rule, so a user with no transactions yet but one unread notification (e.g. a failed price update) or a yearly target already set does not see the card.
- Fix: show the card when there are no transactions (holdings empty, or a transactions count), not when "all tiles are empty". Data: `GET /holdings` rows or `GET /transactions?limit=1` already available.

#### DB-38 Portfolio value empty state: "€ 0,00" figure missing
- Category: missing element. Severity: low
- Visual: confirmed (Dashboard-empty vs empty-dashboard).
- Design: `<div class="ep-kpi-value ep-muted">€&nbsp;0,00</div><div class="ep-kpi-sub"><span>No holdings yet.</span></div>` (no age badge, no footer).
- App: `PortfolioValueTile.tsx:12-15,25` only `<p className="text-sm text-muted-foreground">No holdings yet.</p>`.
- Fix: add the muted 28px "€ 0,00" above "No holdings yet." (13px).

### 3.11 Loading state

#### DB-39 Skeletons are generic instead of per-tile shapes; titles hidden detail
- Category: missing state. Severity: medium
- Visual: corrected — confirmed generic skeletons (Dashboard-loading vs state-loading-dashboard), and the app's `bg-muted` bars on white are barely visible (near-white), whereas the design's #e6eaef skeletons read clearly; the design also keeps the plan advice notice and the Unread tile in the first row. Severity stays medium.
- Design: `Dashboard-loading.dc.html` `<div class="ep-grid" aria-busy="true">`; every tile keeps its title row (Portfolio value + a 150x22 badge skeleton; Yearly progress + "2026"; plan h3; labels h3 + "Score −100 to +100" caption) and draws skeletons matching the filled layout: PV value 70%x30, sub 55%x16, footer 35%x16; YP value 80%x30, bar 100%x8 fully rounded, two lines 65%/85%; notifications three two-line items (45/90, 55/75, 40/85 %, 16px, gap 6); plan amount 40%x28 then two bordered sale rows each with two text skeletons and a 120x36 button skeleton, and the advice notice already visible; labels four 40px bordered rows with a name skeleton and a 96-118x24 badge skeleton. `.ep-skel { background: var(--skeleton) /* #e6eaef */; border-radius: 4px; animation: ep-pulse 1.6s ease-in-out infinite }` pulsing to `--muted`, disabled under reduced motion (`bundle.css:157-159`).
- App: `DashboardPage.tsx:10-17,116` one `TileSkeleton` for all tiles: two bars (`h-8 w-1/2`, `h-4 w-3/4`) `bg-muted animate-pulse`, `aria-label="Loading {title}"`; no `aria-busy` on the grid; right-side title items (year, caption) are absent because titles have no slot (DB-06).
- Fix: give each tile its own skeleton matching the design, use `--skeleton` colour with the 1.6s pulse, and set `aria-busy` while any tile loads.

### 3.12 Stale-data state

#### DB-40 Page-level "Market data unavailable" alert missing
- Category: missing state. Severity: high
- Visual: not visible (no app stale screenshot; Dashboard-stale design only).
- Design: `Dashboard-stale.dc.html`, between header and grid: `<div class="ep-alert ep-alert-warning" role="status"><svg class="ep-i"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><path d="M12 9v4M12 17h.01"/></svg><div><p class="ep-alert-title">Market data unavailable</p>Values, labels and this month's plan use prices from 20 nov, 18:35. They update when the provider is back.</div></div>`; `bundle.css:77-81` warning subtle fill/border/text, 13px/18px, 12/16px padding, radius 8, title 14px 600.
- App: no page alert; only the portfolio tile's badge changes (`PortfolioValueTile.tsx:46`).
- Fix: render the warning alert on the Dashboard when the quote refresh reports stale held Symbols. Data: `POST /symbols/quotes/refresh` returns `QuoteRefreshView[].stale` (already used by `anyHeldStale`), `HoldingsResponse.prices_as_of` gives the time. A provider-down signal independent of opening the page is not exposed (notification kind `provider_unavailable` exists); acceptable with the refresh result.

#### DB-41 Stale badge copy and icon (portfolio tile)
- Category: wrong copy. Severity: medium
- Visual: not visible (no app stale screenshot).
- Design: `<span class="ep-age ep-age-stale"><svg warning-triangle/>Stale: prices from 20 nov</span>` in the title row; `bundle.css:74` warning text/subtle/border tokens.
- App: `components/DataAgeBadge.tsx:45-51` `border-amber-400 bg-amber-50 text-amber-900` with "Stale Prices as of 20 nov 2026, 18:35 · 1 d old" (no colon, date with year and time, age suffix, no icon); raw Tailwind amber instead of `--status-warning-*`.
- Fix: stale variant "Stale: prices from {d mmm}" with the triangle icon and status-warning tokens.

#### DB-42 Stale badge missing on the plan's suggested amount
- Category: needs backend. Severity: medium
- Visual: not visible (no app stale screenshot).
- Design: `Dashboard-stale.dc.html` plan amount row: `...≈ €&nbsp;1.976,40</span><span class="ep-age ep-age-stale"><svg warning/>Stale: prices from 20 nov</span>`.
- App: `PlanTiles.tsx:58-60` no stale indicator.
- Fix: show the stale badge next to the suggested amount when the plan's prices are stale.
- Needs backend: `PlanResponse` has `created_at` and `trigger` but no prices-as-of date or stale flag for the limit prices it used. Add e.g. `PlanResponse.prices_as_of` / `prices_stale` (withdrawal). (Reusing the holdings stale flag in the UI would be a guess about which prices the plan used.)

#### DB-43 Labels footnote in the stale state
- Category: missing state. Severity: low
- Visual: not visible (no app stale screenshot). Note: the design stale footnote drops "Open an ETF for its targets and models." (Dashboard-stale image), which matches the quoted source.
- Design: `Dashboard-stale.dc.html` `<p class="ep-help" style="margin-top: auto">Based on closes up to 20 nov. For a 1-month sell window (1Y analysis period).</p>`.
- App: no stale variant (`LabelsTile.tsx:41` always the advice notice).
- Fix: prefix "Based on closes up to {d mmm}." when stale. Data: `LabelResponse.last_price_date` exists per label; which date to show when they differ is not designed (likely the oldest).

#### DB-44 Notification wording in the design vs API titles
- Category: wrong copy. Severity: low
- Visual: not visible (the inserted notifications use approximate wording; Main vs state-dashboard-with-notifications shows only that titles render and messages do not, which is DB-20).
- Design: titles "Limit price reached", "Label changed to overpriced", "Price update failed", messages "Example Tech Sector UCITS ETF reached this month's limit price € 61,20", "Using stored data from 20 nov. Retried automatically.".
- App: displays whatever `NotificationView.title` the backend writes (`UnreadNotificationsTile.tsx:29-32`); the backend wording was not compared (outside this slice; the D03 auditor covers notification copy).
- Fix: none here unless D03 finds differences.

### 3.13 Found in the visual check

#### DB-45V Inline links are not underlined, use the wrong colour and weight
- Category: wrong style/token. Severity: medium
- Visual: new (Main vs desktop-dashboard; Dashboard-empty vs empty-dashboard). Design links "View wallet", "All notifications", "Open withdrawal plan" are underlined at rest, regular weight, in navy `--primary` (#1f3d63). App links "Open Wallet", "Search symbols" (Symbols tile), "Set your yearly target", and the first-run "Import" / "Add a transaction" / "Settings" are teal-blue, 500 weight and not underlined (underline only on hover). Same for "All notifications" and the notification item titles (Main vs state-dashboard-with-notifications).
- Design: `bundle.css:25` `a { color: var(--primary); text-underline-offset: 2px; }` (browser default underline kept); only nav, table and button links remove it (`bundle.css:33,198,274`).
- App: shared class `font-medium text-primary underline-offset-4 hover:underline` at `features/wallet/PortfolioValueTile.tsx:10`, `features/notifications/UnreadNotificationsTile.tsx:8`, `features/withdrawal/PlanTiles.tsx:24`, `features/dashboard/DashboardPage.tsx:29,36,45`, `features/marketdata/SymbolsTile.tsx:11` (same pattern elsewhere: `features/wallet/WalletPage.tsx:103,106`, `features/wallet/HoldingsTable.tsx:39`, `features/notifications/NotificationsPage.tsx:103`, `features/marketdata/SymbolsTable.tsx:90`).
- Fix: one shared link style (or base `a` rule in `index.css`): `text-primary underline underline-offset-2`, regular weight; links inside tables use foreground colour with hover underline (DB-30). The colour itself follows from SH-01.

---

## Summary of "needs backend" items
1. DB-14: projected share of the yearly target for the hatched bar segment: `PlanSummary.projected_progress` (withdrawal).
2. DB-42: plan price date / stale flag for "Stale: prices from ..." on the suggested amount: `PlanResponse.prices_as_of` + `prices_stale` (withdrawal).
3. DB-33: labels for held ETFs only: no `held` filter on `GET /valuation/labels` (valuation; or a frontend join with `GET /holdings` from portfolio).
4. DB-32 (optional): the label board's sell window ("1-month") is not exposed on `GET /valuation/labels` (valuation); spec 08 fixes it, so copy may hard-code it.
5. DB-10 (optional): held ETF count: derivable from `HoldingsResponse.rows`; `held_count` (portfolio) only if counting in the UI is unwanted.

## Spec conflicts (owner decides)
- SH-14: "Soon" non-link item vs `01-account-access.md:139` "marked "coming soon"".
- SH-17: identifier in the shell vs `01-account-access.md:70` "current account identifier, for the shell".
- SH-24: wrapping layout vs `D02:69` "Out of scope ... Phone layouts".
- DB-17 and DB-32: advice notice only in the plan tile vs `10-withdrawal-plan.md:127` "The F35 notice is shown on the plan and on the Dashboard tiles."
- DB-33: held ETFs only vs `08-valuation-projections.md:166` "Labels cover every added symbol." (D02 itself says "one row per held ETF").
- DB-35: no backend status vs `00a-walking-skeleton.md:109` "The SPA shell ... shows that the backend is ready."

## Could not verify
- Runtime rendering: the visual check (above) settles the "Prices as of" badge: it renders in the app screenshots, below the figures. The stale state, hover/focus states and the coming-soon state were not captured from the app; unread notifications were captured only with approximate wording.
- The wordmark SVG in SH-07 is a geometric conversion of the design's CSS-drawn mark (the design contains no SVG for it); compare visually once rendered.
- States the design does not draw: tile load error + Retry (`DashboardPage.tsx:70-96`), "No plan for this month", "Nothing to sell this month" (`PlanBits.tsx:61-67`), Yearly progress with zero shortfall or target met, plan with one sale or more than two, more than three unread notifications, labels with mixed periods, holdings with an incomplete total. Their design treatment is unknown.
- Whether the Playwright smoke (`frontend/e2e/`) depends on "Backend ready" on the Dashboard or on the Symbols tile (not read).
- Backend notification titles/messages versus the design copy (DB-44).
- Dark mode: the design tokens define light only; not compared.
