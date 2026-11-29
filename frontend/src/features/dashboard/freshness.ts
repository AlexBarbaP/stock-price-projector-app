import { createContext, useContext } from "react";

/** What the Dashboard learned from the quote refresh it runs when it opens. */
export type DashboardFreshness = {
  /** The API flagged a Symbol held today as stale. */
  stale: boolean;
  /** The oldest held price (ISO 8601), the API's `prices_as_of`; null without one. */
  pricesAsOf: string | null;
};

const FRESH: DashboardFreshness = { stale: false, pricesAsOf: null };

export const FreshnessContext = createContext<DashboardFreshness>(FRESH);

/** Tiles read the stale flag here, so the refresh runs once for the page, not per tile. */
export const useDashboardFreshness = () => useContext(FreshnessContext);
