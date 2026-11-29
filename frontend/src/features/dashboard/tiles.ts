import type { ComponentType } from "react";
import { PortfolioValueSkeleton, PortfolioValueTile } from "@/features/wallet/PortfolioValueTile";
import { LabelsSkeleton, LabelsTile } from "@/features/valuation/LabelsTile";
import {
  MonthPlanSkeleton,
  MonthPlanTile,
  YearlyProgressSkeleton,
  YearlyProgressTile,
} from "@/features/withdrawal/PlanTiles";
import {
  UnreadNotificationsSkeleton,
  UnreadNotificationsTile,
} from "@/features/notifications/UnreadNotificationsTile";

/** Grid columns of 12, as the design lays them out. */
export type TileSpan = 4 | 5 | 7 | 12;

export type DashboardTile = {
  id: string;
  /** Lower comes first. */
  order: number;
  span: TileSpan;
  /** The tile's name: its error card and its loading region are named with it. */
  title: string;
  /** Draws its own card (title row included); may suspend (`useSuspenseQuery`). */
  component: ComponentType;
  /** The card's shape while `component` loads (D02 Dashboard-loading). */
  skeleton: ComponentType;
};

/** Tiles of the Dashboard in the designed order: three KPI tiles, then the plan and the labels. */
export const dashboardTiles: DashboardTile[] = [
  {
    id: "portfolio-value",
    order: 10,
    span: 4,
    title: "Portfolio value",
    component: PortfolioValueTile,
    skeleton: PortfolioValueSkeleton,
  },
  {
    id: "yearly-progress",
    order: 12,
    span: 4,
    title: "Yearly progress",
    component: YearlyProgressTile,
    skeleton: YearlyProgressSkeleton,
  },
  {
    id: "unread-notifications",
    order: 14,
    span: 4,
    title: "Unread notifications",
    component: UnreadNotificationsTile,
    skeleton: UnreadNotificationsSkeleton,
  },
  {
    id: "month-plan",
    order: 20,
    span: 7,
    title: "This month's plan",
    component: MonthPlanTile,
    skeleton: MonthPlanSkeleton,
  },
  {
    id: "valuation-labels",
    order: 22,
    span: 5,
    title: "Valuation labels",
    component: LabelsTile,
    skeleton: LabelsSkeleton,
  },
];
