import type { ComponentType } from "react";

export type DashboardTile = {
  id: string;
  /** Lower comes first. */
  order: number;
  title: string;
  /** May suspend (for example `useSuspenseQuery`); the grid shows a skeleton meanwhile. */
  component: ComponentType;
};

/** Tiles of the Dashboard. A later spec pushes its tile here; empty until then. */
export const dashboardTiles: DashboardTile[] = [];
