import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useEffect } from "react";
import { listLabelsOptions } from "@/api/generated/@tanstack/react-query.gen";
import type { TileProps } from "@/features/dashboard/tiles";
import { ADVICE_NOTICE, formatScore } from "./labels";
import { ValuationLabelBadge } from "@/components/ValuationLabelBadge";

/** The most the API returns per page; the board holds one entry per Symbol, so one page is all of them. */
const LABELS_LIMIT = 100;

/**
 * D02: the valuation label of each Symbol that has a score, from one request.
 * A Symbol without a score has no entry (ADR 0048), so rows are not expected per Symbol.
 */
export function LabelsTile({ onHasData }: TileProps) {
  const { data } = useSuspenseQuery(listLabelsOptions({ query: { limit: LABELS_LIMIT } }));
  const hasData = data.items.length > 0;
  useEffect(() => onHasData(hasData), [onHasData, hasData]);

  if (!hasData) return <p className="text-sm text-muted-foreground">No valuation labels yet.</p>;
  return (
    <div className="flex flex-col gap-3 text-sm">
      <ul className="flex flex-col gap-1">
        {data.items.map((item) => (
          <li key={item.symbol_id}>
            <Link
              to="/symbols/$symbolId"
              params={{ symbolId: item.symbol_id }}
              className="flex items-center justify-between gap-3 rounded px-1 py-1 hover:bg-muted"
            >
              <span className="font-medium">{item.name}</span>
              <span className="flex items-center gap-2 tabular-nums">
                <ValuationLabelBadge label={item.label} />
                <span className="text-muted-foreground">{formatScore(item.score)}</span>
              </span>
            </Link>
          </li>
        ))}
      </ul>
      <p className="text-muted-foreground">{ADVICE_NOTICE}</p>
    </div>
  );
}
