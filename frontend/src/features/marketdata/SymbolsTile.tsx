import { Link } from "@tanstack/react-router";
import { useEffect } from "react";
import type { TileProps } from "@/features/dashboard/tiles";

/** The Dashboard's way into the Symbols page. It shows no data of its own. */
export function SymbolsTile({ onHasData }: TileProps) {
  useEffect(() => onHasData(false), [onHasData]);
  return (
    <div className="flex flex-col gap-3 text-sm">
      <p className="text-muted-foreground">Find an ETF listing and add it to track its prices.</p>
      <Link to="/symbols" className="font-medium text-primary underline-offset-4 hover:underline">
        Search symbols
      </Link>
    </div>
  );
}
