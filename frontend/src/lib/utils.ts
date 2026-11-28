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

const twMerge = extendTailwindMerge({
  extend: { theme: { text: TYPE_SCALE } },
});

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
