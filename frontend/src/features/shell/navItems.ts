export type NavItem = {
  id: string;
  label: string;
  to: "/" | "/wallet" | "/withdrawal-plan" | "/import" | "/notifications" | "/settings";
  /** `soon` items open a placeholder page and carry a "Coming soon" badge. */
  status: "ready" | "soon";
};

/** The shell navigation. A later spec flips an item to `ready` when its screen exists. */
export const navItems: NavItem[] = [
  { id: "dashboard", label: "Dashboard", to: "/", status: "ready" },
  { id: "wallet", label: "Wallet", to: "/wallet", status: "soon" },
  { id: "withdrawal-plan", label: "Withdrawal plan", to: "/withdrawal-plan", status: "soon" },
  { id: "import", label: "Import", to: "/import", status: "soon" },
  { id: "notifications", label: "Notifications", to: "/notifications", status: "soon" },
  { id: "settings", label: "Settings", to: "/settings", status: "ready" },
];
