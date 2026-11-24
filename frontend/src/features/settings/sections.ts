import type { ComponentType } from "react";
import { AccountSection } from "./AccountSection";
import { MarketDataSection } from "./MarketDataSection";

export type SettingsSection = {
  id: string;
  title: string;
  /** Lower comes first. */
  order: number;
  component: ComponentType;
};

/** Sections of Settings. A later spec pushes its section here; Account comes first. */
export const settingsSections: SettingsSection[] = [
  { id: "account", title: "Account", order: 10, component: AccountSection },
  { id: "market-data", title: "Market data", order: 20, component: MarketDataSection },
];
