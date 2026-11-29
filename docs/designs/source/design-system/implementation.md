# Implementation

How the tokens map onto Tailwind CSS v4, shadcn/ui, TanStack Table and Apache ECharts. Copy these blocks into `frontend/src/index.css` and `frontend/src/lib/`; values are generated from `tokens.json` (if the two ever disagree, `tokens.json` wins).

## Tailwind v4 + shadcn CSS variables

Variables live on `:root` (light). A future dark theme only adds a `.dark { … }` block redefining the same names; no component changes. The shadcn names are kept exactly, so `npx shadcn add <component>` output works unchanged.

```css
@import "tailwindcss";
@import "tw-animate-css";
@import "@fontsource/ibm-plex-sans/400.css";
@import "@fontsource/ibm-plex-sans/500.css";
@import "@fontsource/ibm-plex-sans/600.css";
@import "@fontsource/ibm-plex-mono/400.css";

@custom-variant dark (&:is(.dark *));

:root {
  --radius: 0.5rem;
  /* shadcn/ui */
  --background: #f6f7f9;
  --foreground: #17212b;
  --card: #ffffff;
  --card-foreground: var(--foreground);
  --popover: #ffffff;
  --popover-foreground: var(--foreground);
  --primary: #1f3d63;
  --primary-foreground: #ffffff;
  --secondary: #eceff3;
  --secondary-foreground: var(--foreground);
  --muted: #eff2f5;
  --muted-foreground: #57636f;
  --accent: #e5ebf2;
  --accent-foreground: var(--foreground);
  --destructive: #b42318;
  --destructive-foreground: #ffffff;
  --border: #dde2e8;
  --input: #8b96a3;
  --ring: #2f6db5;
  --chart-1: #1f6fb2;
  --chart-2: #d08a00;
  --chart-3: #b5395f;
  --chart-4: #2e9e6a;
  --chart-5: #1f3d63;
  --sidebar: #eef1f4;
  --sidebar-foreground: var(--foreground);
  --sidebar-primary: var(--primary);
  --sidebar-primary-foreground: var(--primary-foreground);
  --sidebar-accent: #e3e9f0;
  --sidebar-accent-foreground: var(--primary);
  --sidebar-border: #dde2e8;
  --sidebar-ring: var(--ring);
  /* app semantics */
  --valuation-overpriced: #1d7a45;
  --valuation-overpriced-foreground: #ffffff;
  --valuation-overpriced-subtle: #e3f3e9;
  --valuation-overpriced-text: #135e33;
  --valuation-on-price: #6b7682;
  --valuation-on-price-foreground: #ffffff;
  --valuation-on-price-subtle: #edf0f3;
  --valuation-on-price-text: #3f4954;
  --valuation-underpriced: #3b6694;
  --valuation-underpriced-foreground: #ffffff;
  --valuation-underpriced-subtle: #e6eef7;
  --valuation-underpriced-text: #2c4f75;
  --gain: #157a3e;
  --loss: #b1361e;
  --model-trend-channel: var(--chart-1);
  --model-monte-carlo: var(--chart-2);
  --model-record-high: var(--chart-3);
  --model-technical: var(--chart-4);
  --model-consensus: var(--chart-5);
  --target-source: var(--foreground);
  --target-source-subtle: #e9eef5;
  --chart-price: var(--foreground);
  --chart-grid: #e7ebef;
  --chart-axis: #8b96a3;
  --chart-today: #57636f;
  --chart-zoom: #c9d1da;
  --chart-zoom-fill: #dbe4ee;
  --status-info: #1e63a6;
  --status-info-subtle: #e7f0fa;
  --status-info-text: #174e85;
  --status-info-border: #b9d1ea;
  --status-warning: #b86e00;
  --status-warning-subtle: #fcf2df;
  --status-warning-text: #8a5100;
  --status-warning-border: #ecc98a;
  --status-error: #b42318;
  --status-error-subtle: #fdecea;
  --status-error-text: #a11d14;
  --status-error-border: #f1b8b2;
  --status-success: #1d7a45;
  --status-success-subtle: #e4f3ea;
  --status-success-text: #136c3a;
  --status-success-border: #b5dcc4;
  --unread: #1e63a6;
  --skeleton: #e6eaef;
  --overlay: rgba(15, 23, 32, 0.40);
  /* elevation and layout */
  --shadow-xs: 0 1px 2px rgba(15, 23, 32, 0.05);
  --shadow-sm: 0 1px 2px rgba(15, 23, 32, 0.06), 0 1px 3px rgba(15, 23, 32, 0.08);
  --shadow-md: 0 4px 12px rgba(15, 23, 32, 0.10), 0 1px 3px rgba(15, 23, 32, 0.06);
  --shadow-lg: 0 16px 40px rgba(15, 23, 32, 0.16), 0 2px 6px rgba(15, 23, 32, 0.08);
  --sidebar-width: 240px;
  --content-max: 1440px;
  --header-height: 64px;
  --control-height: 36px;
  --control-height-sm: 32px;
  --table-row-height: 40px;
  --sheet-width: 480px;
  --dialog-width: 440px;
  --auth-panel-width: 400px;
}

/* .dark { … same names, dark values … }  (not yet: light only, owner decision 2026-11-22) */

@theme inline {
  --font-sans: "IBM Plex Sans", ui-sans-serif, system-ui, "Segoe UI", sans-serif;
  --font-mono: "IBM Plex Mono", ui-monospace, "SF Mono", Menlo, monospace;
  --radius-sm: calc(var(--radius) - 4px);
  --radius-md: calc(var(--radius) - 2px);
  --radius-lg: var(--radius);
  --radius-xl: calc(var(--radius) + 4px);
  --shadow-xs: var(--shadow-xs);
  --shadow-sm: var(--shadow-sm);
  --shadow-md: var(--shadow-md);
  --shadow-lg: var(--shadow-lg);
  --color-background: var(--background);
  --color-foreground: var(--foreground);
  --color-card: var(--card);
  --color-card-foreground: var(--card-foreground);
  --color-popover: var(--popover);
  --color-popover-foreground: var(--popover-foreground);
  --color-primary: var(--primary);
  --color-primary-foreground: var(--primary-foreground);
  --color-secondary: var(--secondary);
  --color-secondary-foreground: var(--secondary-foreground);
  --color-muted: var(--muted);
  --color-muted-foreground: var(--muted-foreground);
  --color-accent: var(--accent);
  --color-accent-foreground: var(--accent-foreground);
  --color-destructive: var(--destructive);
  --color-destructive-foreground: var(--destructive-foreground);
  --color-border: var(--border);
  --color-input: var(--input);
  --color-ring: var(--ring);
  --color-chart-1: var(--chart-1);
  --color-chart-2: var(--chart-2);
  --color-chart-3: var(--chart-3);
  --color-chart-4: var(--chart-4);
  --color-chart-5: var(--chart-5);
  --color-sidebar: var(--sidebar);
  --color-sidebar-foreground: var(--sidebar-foreground);
  --color-sidebar-primary: var(--sidebar-primary);
  --color-sidebar-primary-foreground: var(--sidebar-primary-foreground);
  --color-sidebar-accent: var(--sidebar-accent);
  --color-sidebar-accent-foreground: var(--sidebar-accent-foreground);
  --color-sidebar-border: var(--sidebar-border);
  --color-sidebar-ring: var(--sidebar-ring);
  --color-valuation-overpriced: var(--valuation-overpriced);
  --color-valuation-overpriced-foreground: var(--valuation-overpriced-foreground);
  --color-valuation-overpriced-subtle: var(--valuation-overpriced-subtle);
  --color-valuation-overpriced-text: var(--valuation-overpriced-text);
  --color-valuation-on-price: var(--valuation-on-price);
  --color-valuation-on-price-foreground: var(--valuation-on-price-foreground);
  --color-valuation-on-price-subtle: var(--valuation-on-price-subtle);
  --color-valuation-on-price-text: var(--valuation-on-price-text);
  --color-valuation-underpriced: var(--valuation-underpriced);
  --color-valuation-underpriced-foreground: var(--valuation-underpriced-foreground);
  --color-valuation-underpriced-subtle: var(--valuation-underpriced-subtle);
  --color-valuation-underpriced-text: var(--valuation-underpriced-text);
  --color-gain: var(--gain);
  --color-loss: var(--loss);
  --color-model-trend-channel: var(--model-trend-channel);
  --color-model-monte-carlo: var(--model-monte-carlo);
  --color-model-record-high: var(--model-record-high);
  --color-model-technical: var(--model-technical);
  --color-model-consensus: var(--model-consensus);
  --color-target-source: var(--target-source);
  --color-target-source-subtle: var(--target-source-subtle);
  --color-chart-price: var(--chart-price);
  --color-chart-grid: var(--chart-grid);
  --color-chart-axis: var(--chart-axis);
  --color-chart-today: var(--chart-today);
  --color-chart-zoom: var(--chart-zoom);
  --color-chart-zoom-fill: var(--chart-zoom-fill);
  --color-status-info: var(--status-info);
  --color-status-info-subtle: var(--status-info-subtle);
  --color-status-info-text: var(--status-info-text);
  --color-status-info-border: var(--status-info-border);
  --color-status-warning: var(--status-warning);
  --color-status-warning-subtle: var(--status-warning-subtle);
  --color-status-warning-text: var(--status-warning-text);
  --color-status-warning-border: var(--status-warning-border);
  --color-status-error: var(--status-error);
  --color-status-error-subtle: var(--status-error-subtle);
  --color-status-error-text: var(--status-error-text);
  --color-status-error-border: var(--status-error-border);
  --color-status-success: var(--status-success);
  --color-status-success-subtle: var(--status-success-subtle);
  --color-status-success-text: var(--status-success-text);
  --color-status-success-border: var(--status-success-border);
  --color-unread: var(--unread);
  --color-skeleton: var(--skeleton);
  --color-overlay: var(--overlay);
}

@layer base {
  * { @apply border-border outline-ring/50; }
  body { @apply bg-background text-foreground font-sans text-sm antialiased; font-feature-settings: "tnum" 1; }
  :focus-visible { @apply outline-2 outline-offset-2 outline-ring; }
}
```

This gives utilities such as `bg-valuation-overpriced-subtle text-valuation-overpriced-text`, `text-gain`, `text-loss`, `bg-status-warning-subtle`, `stroke-model-monte-carlo`, `bg-target-source-subtle`. Fonts are self-hosted with `@fontsource` (no runtime call to Google). Tabular numerals are on for the whole body; add `tabular-nums` explicitly on figures in components copied from elsewhere.

Spacing and type use Tailwind's default scale (4px base): `space-1`…`space-12` = `1`…`12`; type styles map to `text-xs` (caption, 12/16), `text-[13px]/[18px]` (small), `text-sm` (body, 14/20), `text-lg` (section-title, 18/28), `text-2xl` (page-title, 24/32), `text-[28px]/9` (kpi).

## shadcn/ui components used

`button`, `badge`, `card`, `table`, `input`, `label`, `form`, `select`, `command` + `popover` (combobox), `toggle-group` (SegmentedControl), `calendar` + `popover` (DateRangePicker), `dialog`, `alert-dialog`, `sheet`, `alert` (InlineWarning, AdviceNotice), `sonner` (Toast), `skeleton`, `progress`, `tooltip`, `switch`, `radio-group`, `sidebar`, `separator`, `breadcrumb`. App components composed from them: `DataAgeBadge`, `ValuationBadge`, `ValuationGauge`, `AdviceNotice`, `KpiTile`, `Stepper`, `SellWindowInput`, `DataTable`, `ChartCard`, `EmptyState`, `Timeline`, `NotificationItem`, `FileDropZone`. Icons: `lucide-react` at 16px, stroke 1.75.

Badge variants to add with `cva`: `info`, `warning`, `error`, `success`; ValuationBadge variants `overpriced`, `on_price`, `underpriced` (the API enum values).

## Number and date formatting

One module, `src/lib/format.ts`, no arithmetic beyond display:

```ts
const nl = (min: number, max = min) => new Intl.NumberFormat("nl-NL", { minimumFractionDigits: min, maximumFractionDigits: max });
const MINUS = "\u2212", MONTHS = ["jan","feb","mrt","apr","mei","jun","jul","aug","sep","okt","nov","dec"];
export const eur = (v: string) => { const n = Number(v); return (n < 0 ? MINUS : "") + "€\u00a0" + nl(2).format(Math.abs(n)); };
export const eurSigned = (v: string) => { const n = Number(v); return (n > 0 ? "+" : n < 0 ? MINUS : "") + "€\u00a0" + nl(2).format(Math.abs(n)); };
export const price = (v: string) => "€\u00a0" + nl(2, 4).format(Number(v));
export const shares = (v: string) => nl(0).format(Number(v));
export const pctSigned = (v: string, dp = 1) => { const n = Number(v); return (n > 0 ? "+" : n < 0 ? MINUS : "") + nl(dp).format(Math.abs(n)) + "%"; };
export const date = (iso: string) => { const d = new Date(iso); return `${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}`; };
```

Money arrives as decimal strings; converting to `Number` for display is acceptable because the value is already rounded by the server (ADR 0004). Never sum or compare in the UI.

## TanStack Table

- Column `meta: { align: "right", numeric: true }` sets `text-right tabular-nums` on header and cell.
- Sorting: `getSortedRowModel` for client-side lists under one page; server sort for paginated lists (`manualSorting`, `manualPagination` with the API cursor).
- Totals: render the API's totals object in `<TableFooter>`; never `reduce` rows.
- Emphasised rows (target source, current month) via `row.original.emphasis` → `bg-target-source-subtle font-semibold`.

## ECharts theme

`src/lib/echarts-theme.ts`. Colours are read from the CSS variables at runtime so the chart follows the tokens (and a future dark theme):

```ts
import * as echarts from "echarts/core";
const css = () => getComputedStyle(document.documentElement);
const tk = (n: string) => css().getPropertyValue(`--${n}`).trim();
export const MODEL_DASH = { trend_channel: [6, 4], monte_carlo: [2, 3], record_high: [10, 3, 2, 3], technical: [4, 2], consensus: [8, 4] } as const;

export function registerEtfTheme() {
  echarts.registerTheme("etfPlanner", {
    color: [tk("chart-1"), tk("chart-2"), tk("chart-3"), tk("chart-4"), tk("chart-5")],
    backgroundColor: "transparent",
    textStyle: { fontFamily: tk("font-sans"), color: tk("muted-foreground"), fontSize: 12 },
    grid: { left: 64, right: 96, top: 48, bottom: 72 },
    timeAxis: { axisLine: { lineStyle: { color: tk("chart-axis") } }, axisTick: { lineStyle: { color: tk("chart-axis") } },
                axisLabel: { color: tk("muted-foreground"), hideOverlap: true }, splitLine: { show: false } },
    valueAxis: { axisLine: { show: false }, axisTick: { show: false }, axisLabel: { color: tk("muted-foreground") },
                 splitLine: { lineStyle: { color: tk("chart-grid") } } },
    categoryAxis: { axisLine: { lineStyle: { color: tk("chart-axis") } }, axisLabel: { color: tk("muted-foreground") } },
    legend: { top: 0, left: 0, icon: "roundRect", itemWidth: 14, itemHeight: 10, itemGap: 16,
              textStyle: { color: tk("foreground"), fontSize: 13 }, inactiveColor: tk("chart-zoom") },
    tooltip: { trigger: "axis", backgroundColor: tk("popover"), borderColor: tk("border"), borderWidth: 1, padding: [8, 12],
               textStyle: { color: tk("popover-foreground"), fontSize: 12 },
               extraCssText: `box-shadow:${tk("shadow-md")};border-radius:8px;font-variant-numeric:tabular-nums;`,
               axisPointer: { type: "line", lineStyle: { color: tk("chart-axis"), width: 1 } } },
    // One object, not an array: ECharts merges the theme's dataZoom into every zoom component's
    // option, so an array styles nothing. Charts add { type: "inside" } and { type: "slider" }.
    dataZoom: { height: 28, bottom: 16, borderColor: tk("chart-zoom"), backgroundColor: tk("muted"),
                fillerColor: tk("chart-zoom-fill"), handleStyle: { color: tk("card"), borderColor: tk("chart-axis") },
                moveHandleSize: 0, brushSelect: false, showDetail: false,
                dataBackground: { lineStyle: { color: tk("chart-axis") }, areaStyle: { color: tk("chart-zoom"), opacity: 0.6 } },
                textStyle: { color: tk("muted-foreground") } },
    line: { symbol: "none", lineStyle: { width: 1.5 } },
    bar: { itemStyle: { borderRadius: [4, 4, 0, 0] } },
  });
}

/* Series recipes */
export const todayMarker = (x: number) => ({ silent: true, symbol: "none", data: [{ xAxis: x }],
  lineStyle: { color: tk("chart-today"), type: "dashed", width: 1 },
  label: { formatter: "Today", color: tk("chart-today"), position: "insideEndTop" } });
/* A band = 4 line series sharing the model's legend name: low (stack base), high−low (stack, areaStyle), high edge, fair (dashed).
   Normal: area opacity 0.08, edges 1px at 60%, fair 2px.  Target source: area 0.20, edges 2px solid, fair 2.5px, endLabel "High € …", z +2. */
```

Use `renderer: "svg"` for crisp lines, `echarts/core` with only `LineChart`, `BarChart`, `GridComponent`, `TooltipComponent`, `LegendComponent`, `DataZoomComponent`, `MarkLineComponent` registered (tree-shaken). Wrap in one `<ChartCard>` component that owns the **Chart / Table** toggle, so every chart gets its table alternative.

Other charts in the app use the same theme: Wallet performance (Portfolio value `chart-5` solid, Net invested `chart-axis` stepped line), Box 3 has no chart, Baseline comparison (bars: actual `chart-5`, baseline `chart-axis`), Longevity (fan: median line `chart-5`, 10th–90th percentile area `chart-5` at 0.12).
