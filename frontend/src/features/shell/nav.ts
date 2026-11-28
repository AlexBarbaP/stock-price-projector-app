import {
  Bell,
  CalendarRange,
  LayoutDashboard,
  Search,
  Settings,
  Upload,
  Wallet,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { AppPath } from "./paths";

export type NavItem = {
  id: string;
  label: string;
  to: AppPath;
  icon: LucideIcon;
  /** `coming-soon` items carry a "Coming soon" badge; no placeholder page exists yet (decision, SH-23). */
  status: "ready" | "coming-soon";
  /** Sub-screens that keep this entry highlighted (Box 3 under Wallet). */
  also?: string[];
};

/** The shell navigation. A later spec flips an item to `ready` when its screen exists. */
export const navItems: NavItem[] = [
  { id: "dashboard", label: "Dashboard", to: "/", icon: LayoutDashboard, status: "ready" },
  { id: "wallet", label: "Wallet", to: "/wallet", icon: Wallet, status: "ready", also: ["/box3"] },
  {
    id: "withdrawal-plan",
    label: "Withdrawal plan",
    to: "/withdrawal-plan",
    icon: CalendarRange,
    status: "ready",
  },
  { id: "import", label: "Import", to: "/import", icon: Upload, status: "ready" },
  {
    id: "notifications",
    label: "Notifications",
    to: "/notifications",
    icon: Bell,
    status: "ready",
  },
  { id: "settings", label: "Settings", to: "/settings", icon: Settings, status: "ready" },
];

/** The footer entry above the account rows; a Symbol page opens below it. */
export const searchSymbolsItem: NavItem = {
  id: "search-symbols",
  label: "Search symbols",
  to: "/symbols",
  icon: Search,
  status: "ready",
};

const under = (path: string, prefix: string) => path === prefix || path.startsWith(`${prefix}/`);

/** The entry is current on its own path and on any path below it or listed in `also`; "/" matches only itself, as no path starts with "//". */
export function isCurrent(item: NavItem, pathname: string): boolean {
  return [item.to, ...(item.also ?? [])].some((prefix) => under(pathname, prefix));
}
