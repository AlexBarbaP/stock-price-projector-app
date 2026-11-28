import type { LinkScreen, NotificationLinkView } from "@/api/generated";
import type { AppPath } from "@/features/shell/paths";

/** Routes a notification can open without an id: the shell pages plus the Symbols list. */
export type NotificationRoute = AppPath | "/symbols";

/** Where a notification's link goes: a route, with the symbol id for a symbol page. */
export type NotificationTarget =
  | { to: NotificationRoute }
  | { to: "/symbols/$symbolId"; params: { symbolId: string } }
  | { to: "/settings"; search: { section: string } };

/** The one map from a link screen to its target and its label ("Open withdrawal plan"). */
const screens: Record<LinkScreen, { target: NotificationTarget | null; label: string }> = {
  symbol: { target: null, label: "Open symbol" }, // needs the link's id, see below
  symbols: { target: { to: "/symbols" }, label: "Open symbols" },
  withdrawal_plan: { target: { to: "/withdrawal-plan" }, label: "Open withdrawal plan" },
  wallet: { target: { to: "/wallet" }, label: "Open wallet" },
  import: { target: { to: "/import" }, label: "Open import" },
  settings: { target: { to: "/settings" }, label: "Open settings" },
  market_data_settings: {
    target: { to: "/settings", search: { section: "market-data" } },
    label: "Open market data settings",
  },
};

/** The target of a notification's related screen; an unknown screen, a symbol link without
 * an id or no link gives `null`. */
export function notificationLink(link: NotificationLinkView | null): NotificationTarget | null {
  if (!link) return null;
  if (link.screen === "symbol") {
    return link.id ? { to: "/symbols/$symbolId", params: { symbolId: link.id } } : null;
  }
  return screens[link.screen]?.target ?? null;
}

/** The text of a notification's link, from its screen; "Open" for a screen this build does not know. */
export function notificationLinkLabel(link: NotificationLinkView | null): string {
  return (link && screens[link.screen]?.label) ?? "Open";
}
