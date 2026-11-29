import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { listLabelsOptions } from "@/api/generated/@tanstack/react-query.gen";
import { ValuationLabelBadge } from "@/components/ValuationLabelBadge";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableRow } from "@/components/ui/table";
import { DashboardCard } from "@/features/dashboard/DashboardCard";
import { useDashboardFreshness } from "@/features/dashboard/freshness";
import { formatShortDate } from "@/lib/format";
import { PERIOD_PRESETS } from "./labels";

/** The most the API returns per page; the board holds one entry per Symbol, so one page is all of them. */
const LIMIT = 100;
const TITLE = "Valuation labels";
const CAPTION = <span className="text-caption text-muted-foreground">Score −100 to +100</span>;

/** D02 loading: the title and caption stay; four bordered rows of a name and a badge. */
export function LabelsSkeleton() {
  return (
    <DashboardCard title={TITLE} aside={CAPTION} loading className="gap-2">
      {["w-[60%]", "w-[50%]", "w-[65%]", "w-[55%]"].map((name) => (
        <div
          key={name}
          className="flex h-10 items-center justify-between gap-3 border-b border-border last:border-b-0"
        >
          <Skeleton className={`h-4 ${name}`} />
          <Skeleton className="h-6 w-24" />
        </div>
      ))}
    </DashboardCard>
  );
}

/**
 * D02: the valuation label of each Symbol that has a score, from one request (Labels cover every
 * added symbol, spec 08). A Symbol without a score has no entry (ADR 0048).
 */
export function LabelsTile() {
  const { data } = useSuspenseQuery(listLabelsOptions({ query: { limit: LIMIT } }));
  const { stale } = useDashboardFreshness();

  if (data.items.length === 0) {
    return (
      <DashboardCard title={TITLE} aside={CAPTION} className="gap-2">
        <p className="text-small text-muted-foreground">
          Each ETF you hold gets a label: overpriced, on price or underpriced.
        </p>
      </DashboardCard>
    );
  }
  const periods = [...new Set(data.items.map((item) => item.period))];
  const analysis =
    periods.length === 1
      ? ` (${PERIOD_PRESETS.find((p) => p.value === periods[0])?.label ?? periods[0]} analysis period)`
      : "";
  // ISO dates sort as text, so the oldest close is the smallest.
  const oldestClose = data.items.map((item) => item.last_price_date).sort()[0];
  return (
    <DashboardCard title={TITLE} aside={CAPTION} className="gap-2">
      <Table bare className="table-auto">
        <caption className="sr-only">Current valuation label and score per ETF</caption>
        <TableBody>
          {data.items.map((item) => (
            <TableRow key={item.symbol_id}>
              <TableCell className="whitespace-normal">
                <Link
                  to="/symbols/$symbolId"
                  params={{ symbolId: item.symbol_id }}
                  className="text-foreground hover:underline"
                >
                  {item.name}
                </Link>
              </TableCell>
              <TableCell align="right">
                <ValuationLabelBadge label={item.label} score={item.score} />
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <p className="mt-auto text-caption font-normal text-muted-foreground">
        {stale && oldestClose ? `Based on closes up to ${formatShortDate(oldestClose)}. ` : ""}
        For a 1-month sell window{analysis}.{!stale && " Open an ETF for its targets and models."}
      </p>
    </DashboardCard>
  );
}
