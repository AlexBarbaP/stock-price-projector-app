import type { ComponentType } from "react";
import { SymbolsTile } from "@/features/marketdata/SymbolsTile";
import { PortfolioValueTile } from "@/features/wallet/PortfolioValueTile";
import { LabelsTile } from "@/features/valuation/LabelsTile";
import { MonthPlanTile, YearlyProgressTile } from "@/features/withdrawal/PlanTiles";
import { UnreadNotificationsTile } from "@/features/notifications/UnreadNotificationsTile";

export type TileProps = {
  /** Stable across renders; safe in an effect dependency list. */
  onHasData: (hasData: boolean) => void;
};

export type DashboardTile = {
  id: string;
  /** Lower comes first. */
  order: number;
  title: string;
  /**
   * May suspend (for example `useSuspenseQuery`); the grid shows a skeleton meanwhile.
   * Call `onHasData(false)` (in an effect) when the tile has nothing to show. A tile that
   * never reports counts as having data. The first-run empty state shows while no tile
   * has data.
   */
  component: ComponentType<TileProps>;
};

/** Tiles of the Dashboard. A later spec pushes its tile here. */
export const dashboardTiles: DashboardTile[] = [
  { id: "portfolio-value", order: 10, title: "Portfolio value", component: PortfolioValueTile },
  { id: "yearly-progress", order: 12, title: "Yearly progress", component: YearlyProgressTile },
  { id: "month-plan", order: 14, title: "This month's plan", component: MonthPlanTile },
  { id: "valuation-labels", order: 20, title: "Valuation labels", component: LabelsTile },
  {
    id: "unread-notifications",
    order: 50,
    title: "Unread notifications",
    component: UnreadNotificationsTile,
  },
  { id: "symbols", order: 60, title: "Symbols", component: SymbolsTile },
];
