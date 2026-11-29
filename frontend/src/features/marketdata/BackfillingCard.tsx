import { Clock, LineChart, Table2 } from "lucide-react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { SegmentedControl } from "@/components/ui/segmented-control";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDate } from "@/lib/format";

const RANGES = ["1M", "6M", "1Y", "5Y", "10Y", "Max"].map((label) => ({
  value: label,
  label,
}));
const VIEWS = [
  {
    value: "chart",
    label: (
      <span className="inline-flex items-center gap-1.5">
        <LineChart aria-hidden="true" className="size-4" />
        Chart
      </span>
    ),
  },
  {
    value: "table",
    label: (
      <span className="inline-flex items-center gap-1.5">
        <Table2 aria-hidden="true" className="size-4" />
        Table
      </span>
    ),
  },
];
const noop = () => undefined;

/**
 * Symbol-backfilling: the Price history card while the history loads. Both controls are disabled,
 * the plot is a skeleton and a box says what is happening. The first trading day comes from the
 * API; when it is not known yet the copy leaves the date out.
 */
export function BackfillingCard({ firstTradingDate }: { firstTradingDate: string | null }) {
  const since = firstTradingDate ? `, ${formatDate(firstTradingDate)}` : "";
  const from = firstTradingDate ? formatDate(firstTradingDate) : "the first trading day";
  return (
    <Card aria-label="Price history" aria-busy="true">
      <CardHeader
        actions={
          <>
            <SegmentedControl
              aria-label="Range"
              options={RANGES}
              value="Max"
              onValueChange={noop}
              disabled
            />
            <SegmentedControl
              aria-label="View"
              options={VIEWS}
              value="chart"
              onValueChange={noop}
              disabled
            />
          </>
        }
      >
        <CardTitle as="h2">Price history</CardTitle>
        <CardDescription>
          Daily close since the first trading day{since}. Scroll or drag the slider to zoom.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-6">
        <div className="relative flex gap-4">
          <div className="flex flex-col justify-between py-1">
            {[0, 1, 2, 3, 4, 5].map((n) => (
              <Skeleton key={n} className="h-3 w-10" />
            ))}
          </div>
          <Skeleton className="h-[388px] flex-1" />
          <div
            role="status"
            className="absolute top-1/2 left-1/2 flex -translate-x-1/2 -translate-y-1/2 items-start gap-3 rounded-lg border border-border bg-card px-4 py-3 shadow-sm"
          >
            <Clock aria-hidden="true" className="mt-0.5 size-4 text-muted-foreground" />
            <div className="flex flex-col">
              <b className="text-body-strong font-semibold">Loading full price history…</b>
              <span className="text-small text-muted-foreground">
                Daily closes from {from} to today
              </span>
            </div>
          </div>
        </div>
        <Skeleton className="h-9 w-full" />
      </CardContent>
    </Card>
  );
}
