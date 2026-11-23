export type NavItem = {
  id: string;
  label: string;
  to: "/" | "/wallet" | "/withdrawal-plan" | "/import" | "/notifications" | "/settings";
  /** `coming-soon` items open a placeholder page and carry a "Coming soon" badge. */
  status: "ready" | "coming-soon";
};

/** The shell navigation. A later spec flips an item to `ready` when its screen exists. */
export const navItems: NavItem[] = [
  { id: "dashboard", label: "Dashboard", to: "/", status: "ready" },
  { id: "wallet", label: "Wallet", to: "/wallet", status: "coming-soon" },
  {
    id: "withdrawal-plan",
    label: "Withdrawal plan",
    to: "/withdrawal-plan",
    status: "coming-soon",
  },
  { id: "import", label: "Import", to: "/import", status: "coming-soon" },
  { id: "notifications", label: "Notifications", to: "/notifications", status: "coming-soon" },
  { id: "settings", label: "Settings", to: "/settings", status: "ready" },
];
