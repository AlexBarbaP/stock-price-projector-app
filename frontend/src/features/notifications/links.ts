import type { LinkScreen, NotificationLinkView } from "@/api/generated";
import type { AppPath } from "@/features/shell/paths";

/** Routes a notification can open without an id: the shell pages plus the Symbols list. */
export type NotificationRoute = AppPath | "/symbols";

/** Where a notification's "Open" link goes: a route, with the symbol id for a symbol page. */
export type NotificationTarget =
  | { to: NotificationRoute }
  | { to: "/symbols/$symbolId"; params: { symbolId: string } }
  | { to: "/settings"; search: { section: string } };

/** Screens that need no id, mapped to the route that shows them. */
const screenRoutes: Partial<Record<LinkScreen, NotificationRoute>> = {
  wallet: "/wallet",
  withdrawal_plan: "/withdrawal-plan",
  import: "/import",
  settings: "/settings",
  symbols: "/symbols",
};

/** The target of a notification's related screen; an unknown screen, a symbol link without
 * an id or no link gives `null`. */
export function notificationLink(link: NotificationLinkView | null): NotificationTarget | null {
  if (!link) return null;
  if (link.screen === "symbol") {
    return link.id ? { to: "/symbols/$symbolId", params: { symbolId: link.id } } : null;
  }
  if (link.screen === "market_data_settings") {
    return { to: "/settings", search: { section: "market-data" } };
  }
  const to = screenRoutes[link.screen];
  return to ? { to } : null;
}

/** The text of a notification's link: "Open market data settings" for that screen, else "Open". */
export function notificationLinkLabel(link: NotificationLinkView | null): string {
  return link?.screen === "market_data_settings" ? "Open market data settings" : "Open";
}
