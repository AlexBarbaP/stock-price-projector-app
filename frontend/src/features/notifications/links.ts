import type { LinkScreen, NotificationLinkView } from "@/api/generated";
import type { AppPath } from "@/features/shell/paths";

/** Screens a notification can point to, mapped to the route that shows them. A screen with
 * no route yet (such as `symbol`) is left out, so its notification shows no link. */
const screenRoutes: Partial<Record<LinkScreen, AppPath>> = {
  wallet: "/wallet",
  withdrawal_plan: "/withdrawal-plan",
  import: "/import",
  settings: "/settings",
};

/** The route of a notification's related screen; an unknown screen or no link gives `null`. */
export function notificationLink(link: NotificationLinkView | null): AppPath | null {
  if (!link) return null;
  return screenRoutes[link.screen] ?? null;
}
