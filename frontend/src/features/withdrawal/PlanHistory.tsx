import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { PlanChangeResponse, PlanHistoryItem } from "@/api/generated";
import {
  getWithdrawalPlanSnapshotOptions,
  listWithdrawalPlanHistoryInfiniteOptions,
} from "@/api/generated/@tanstack/react-query.gen";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Sheet, SheetContent } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { LABEL_TEXT } from "@/components/ValuationLabelBadge";
import {
  formatInstantShortDate,
  formatMoney,
  formatMultiplier,
  formatPrice,
  formatRelative,
  formatShares,
} from "@/lib/format";
import { parseIntegerInput } from "@/lib/integer";
import { cn } from "@/lib/utils";
import { MonthTable, type SymbolOf } from "./MonthTable";
import { TRIGGER_TEXT, monthLongName } from "./text";

type Sentence = { title: string; rest: string };

/** The month number of a plan month, "2026-11" as 11. */
const planMonthNumber = (planMonth: string) => parseIntegerInput(planMonth.slice(5, 7)) ?? 0;

/** "2026-11" as November. */
const planMonthName = (planMonth: string) => monthLongName(planMonthNumber(planMonth));

function list(parts: string[]) {
  if (parts.length <= 1) return parts.join("");
  return `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}`;
}

function shareChanges(item: PlanHistoryItem, symbolOf: SymbolOf) {
  const planMonth = planMonthNumber(item.plan_month);
  return item.detail.share_changes
    .map((x) => {
      const change = `${formatShares(x.previous_shares)} → ${formatShares(x.shares)}`;
      const name = symbolOf(x.symbol_id).name;
      return x.month === planMonth
        ? `${name} ${change} shares this month`
        : `${monthLongName(x.month)} ${change} shares of ${name}`;
    })
    .join("; ");
}

function saleSentence(item: PlanHistoryItem, symbolOf: SymbolOf): Sentence {
  const d = item.detail;
  const title = d.sale
    ? `Sale recorded: ${formatShares(d.sale.shares)} × ${symbolOf(d.sale.symbol_id).name} @ ${formatPrice(d.sale.price)}`
    : TRIGGER_TEXT["sale-recorded"];
  const changes = shareChanges(item, symbolOf);
  if (changes) return { title, rest: `· plan recalculated. ${changes}.` };
  if (d.still_to_sell != null) {
    return {
      title,
      rest: `· plan recalculated, ${formatMoney(d.still_to_sell)} left for ${planMonthName(item.plan_month)}.`,
    };
  }
  return { title, rest: "· plan recalculated." };
}

function pricesSentence(item: PlanHistoryItem, symbolOf: SymbolOf): Sentence {
  const d = item.detail;
  const title = TRIGGER_TEXT.daily;
  if (d.suggestion_unchanged) return { title, rest: "· no change to the suggestion." };
  if (d.limit_prices.length === 0) return { title, rest: "· plan recalculated." };
  const prices = d.limit_prices.map(
    (p) => `${formatPrice(p.limit_price)} (${symbolOf(p.symbol_id).name})`,
  );
  return {
    title,
    rest: `· plan recalculated. ${planMonthName(item.plan_month)} limit prices ${list(prices)}.`,
  };
}

function scalingSentence(item: PlanHistoryItem): Sentence {
  const d: PlanChangeResponse = item.detail;
  const title = TRIGGER_TEXT["scaling-changed"];
  const label = item.portfolio_label;
  if (!label || item.multiplier == null || d.previous_multiplier == null) {
    return { title, rest: "· plan recalculated." };
  }
  const before =
    d.previous_portfolio_label && d.previous_portfolio_label !== label
      ? `${LABEL_TEXT[d.previous_portfolio_label]} × ${formatMultiplier(d.previous_multiplier)} → ${LABEL_TEXT[label]}`
      : `${LABEL_TEXT[label]} × ${formatMultiplier(d.previous_multiplier)} →`;
  return {
    title,
    rest: `· ${before} × ${formatMultiplier(item.multiplier)} · plan recalculated.`,
  };
}

/** The design's sentence for a history entry, from the API's Plan change (WP-32, WP-33). */
function sentence(item: PlanHistoryItem, symbolOf: SymbolOf): Sentence {
  switch (item.trigger) {
    case "daily":
      return pricesSentence(item, symbolOf);
    case "sale-recorded":
      return saleSentence(item, symbolOf);
    case "scaling-changed":
      return scalingSentence(item);
    case "target-changed":
      return {
        title: `${TRIGGER_TEXT["target-changed"]} to ${formatMoney(item.target)}`,
        rest:
          item.detail.previous_target != null
            ? `(was ${formatMoney(item.detail.previous_target)}) · plan recalculated.`
            : "· plan recalculated.",
      };
    case "first-view":
      return { title: TRIGGER_TEXT["first-view"], rest: "" };
    default:
      return { title: TRIGGER_TEXT[item.trigger], rest: "· plan recalculated." };
  }
}

/** Sales and target changes are the key events: their pip is filled. */
const KEY_TRIGGERS = new Set(["sale-recorded", "target-changed"]);

function HistoryEntry({
  item,
  symbolOf,
  onView,
}: {
  item: PlanHistoryItem;
  symbolOf: SymbolOf;
  onView: (item: PlanHistoryItem) => void;
}) {
  const { title, rest } = sentence(item, symbolOf);
  const key = KEY_TRIGGERS.has(item.trigger);
  return (
    <li className="relative grid grid-cols-[64px_9px_1fr] items-start gap-3 pb-3 text-small last:pb-0">
      <time dateTime={item.created_at} className="tnum text-right text-muted-foreground">
        {formatInstantShortDate(item.created_at)}
      </time>
      <span
        aria-hidden="true"
        data-key={key ? "true" : undefined}
        className={cn(
          "relative z-10 mt-1 size-[9px] rounded-full border-2",
          key ? "border-primary bg-primary" : "border-input bg-card",
        )}
      />
      <div>
        <b className="font-semibold">{title}</b>
        {rest && <span className="text-muted-foreground"> {rest}</span>}
        {!item.detail.suggestion_unchanged && (
          <>
            {" "}
            <Button variant="link" className="text-small" onClick={() => onView(item)}>
              View snapshot
            </Button>
          </>
        )}
        {formatRelative(item.created_at) === "just now" && (
          <>
            {" "}
            <Badge variant="info">Just now</Badge>
          </>
        )}
      </div>
    </li>
  );
}

/** "View snapshot" (no design, W15): the stored plan in a wide sheet, read-only. */
function SnapshotSheet({
  item,
  symbolOf,
  onClose,
}: {
  item: PlanHistoryItem;
  symbolOf: SymbolOf;
  onClose: () => void;
}) {
  const query = useQuery(
    getWithdrawalPlanSnapshotOptions({ path: { snapshot_id: item.snapshot_id } }),
  );
  const snapshot = query.data;
  const s = snapshot?.summary;
  const { title, rest } = sentence(item, symbolOf);
  return (
    <Sheet open onOpenChange={(open) => !open && onClose()}>
      <SheetContent
        title={`Plan snapshot of ${formatInstantShortDate(item.created_at)}`}
        subtitle={`${title} ${rest}`.trim()}
        className="w-[min(1120px,100vw)]"
      >
        {query.isPending && <Skeleton className="h-64 w-full" />}
        {query.isError && <Alert tone="error">Could not load the snapshot.</Alert>}
        {snapshot && s && (
          <p className="tnum text-body-strong">
            Withdrawn {formatMoney(s.withdrawn_so_far)} of {formatMoney(s.target)} ({snapshot.year})
          </p>
        )}
        {snapshot && <MonthTable plan={snapshot} symbolOf={symbolOf} />}
      </SheetContent>
    </Sheet>
  );
}

/** D09 Plan history (WP-31 to WP-37): a timeline of the year's recalculations, latest first. */
export function PlanHistory({ symbolOf }: { symbolOf: SymbolOf }) {
  const [viewing, setViewing] = useState<PlanHistoryItem | null>(null);
  const query = useInfiniteQuery({
    ...listWithdrawalPlanHistoryInfiniteOptions(),
    // An empty page param (not null): the generated client treats null as an object.
    initialPageParam: {} as { query?: { cursor?: string } } | string | null,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  });
  const items = query.data?.pages.flatMap((page) => page.items) ?? [];
  return (
    <Card
      id="history"
      aria-labelledby="history-heading"
      className="col-span-12 grid scroll-mt-6 grid-cols-12 gap-4 p-5"
    >
      <div className="col-span-12 md:col-span-3">
        <h2 id="history-heading" className="text-card-title">
          Plan history
        </h2>
        <p className="mt-1 text-small text-muted-foreground">
          Each recalculation keeps a snapshot. Latest first.
        </p>
      </div>
      <div className="col-span-12 flex flex-col gap-3 md:col-span-9">
        {query.isPending && <Skeleton className="h-24 w-full" />}
        {query.isError && <Alert tone="error">Could not load the plan history.</Alert>}
        {query.isSuccess && items.length === 0 && (
          <p className="text-small text-muted-foreground">No earlier plans this year.</p>
        )}
        {items.length > 0 && (
          <ol className="relative before:absolute before:top-2 before:bottom-2 before:left-[80px] before:w-px before:bg-border">
            {items.map((item) => (
              <HistoryEntry
                key={item.snapshot_id}
                item={item}
                symbolOf={symbolOf}
                onView={setViewing}
              />
            ))}
          </ol>
        )}
        {query.hasNextPage && (
          <div>
            <Button
              variant="ghost"
              size="sm"
              disabled={query.isFetchingNextPage}
              onClick={() => void query.fetchNextPage()}
            >
              Show older changes
            </Button>
          </div>
        )}
      </div>
      {viewing && (
        <SnapshotSheet item={viewing} symbolOf={symbolOf} onClose={() => setViewing(null)} />
      )}
    </Card>
  );
}
