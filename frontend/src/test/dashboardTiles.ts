import { dashboardTiles } from "@/features/dashboard/tiles";

const all = [...dashboardTiles];

/** Tile tests show one tile (or a few) so the page asks only for the requests the test stubs. */
export function showTiles(...ids: string[]) {
  dashboardTiles.length = 0;
  dashboardTiles.push(...all.filter((tile) => ids.includes(tile.id)));
}
