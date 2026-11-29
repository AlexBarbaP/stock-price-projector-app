import { type ClassValue, clsx } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

/**
 * The design type scale (index.css @theme --text-*): tailwind-merge must know these are font
 * sizes, or it takes text-small for a colour and drops it beside text-muted-foreground.
 */
const TYPE_SCALE = [
  "kpi",
  "page-title",
  "section-title",
  "card-title",
  "body",
  "body-strong",
  "small",
  "caption",
  "mono",
];

/**
 * The design size tokens (index.css @theme --spacing-*): tailwind-merge must know these are
 * spacing values, or h-table-row-height and a caller's h-12 both stay and the token wins in the CSS.
 */
const SIZE_TOKENS = [
  "sidebar-width",
  "content-max",
  "header-height",
  "control-height",
  "control-height-sm",
  "table-row-height",
  "sheet-width",
  "dialog-width",
  "auth-panel-width",
];

const twMerge = extendTailwindMerge({
  extend: { theme: { text: TYPE_SCALE, spacing: SIZE_TOKENS } },
});

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
