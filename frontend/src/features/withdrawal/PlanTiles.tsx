import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Check } from "lucide-react";
import { getWithdrawalPlanOptions } from "@/api/generated/@tanstack/react-query.gen";
import type { SuggestedSaleResponse } from "@/api/generated";
import { AdviceNotice } from "@/components/AdviceNotice";
import { DataAgeBadge } from "@/components/DataAgeBadge";
import { KpiTile } from "@/components/KpiTile";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { DashboardCard, tileFooterClass, tileLinkClass } from "@/features/dashboard/DashboardCard";
import { TransactionFormSheet } from "@/features/wallet/TransactionFormSheet";
import { useAllSymbols } from "@/features/wallet/useAllSymbols";
import {
  formatMoney,
  formatMonth,
  formatPercent,
  formatPrice,
  formatShares,
  toPercent,
} from "@/lib/format";
import { toPlainNumber } from "@/lib/plainNumber";
import { NothingToSell, SETTINGS_LINK } from "./PlanBits";
import { sheetValues, useRecordSale } from "./useRecordSale";

/** Both plan tiles read the same query, so one request serves them. */
const usePlan = () => useSuspenseQuery(getWithdrawalPlanOptions()).data;

/** A decimal string with no non-zero digit. */
const isZero = (amount: string) => !/[1-9]/.test(amount);

/** D02 loading: the title row with the year, then the shapes of the figure, bar and two lines. */
export function YearlyProgressSkeleton() {
  return (
    <DashboardCard title="Yearly progress" variant="label" loading>
      <Skeleton className="h-[30px] w-[80%]" />
      <Skeleton className="h-2 w-full rounded-full" />
      <Skeleton className="h-4 w-[65%]" />
      <Skeleton className="h-4 w-[85%]" />
    </DashboardCard>
  );
}

/** D02 loading: the amount, two bordered sale rows with a button each, and the advice notice. */
export function MonthPlanSkeleton() {
  return (
    <DashboardCard title="This month's plan" loading>
      <Skeleton className="h-7 w-[40%]" />
      {[0, 1].map((row) => (
        <div
          key={row}
          className="flex items-center justify-between gap-3 border-t border-border pt-3"
        >
          <div className="flex w-full flex-col gap-1.5">
            <Skeleton className="h-4 w-[70%]" />
            <Skeleton className="h-4 w-[45%]" />
          </div>
          <Skeleton className="h-9 w-[120px] shrink-0" />
        </div>
      ))}
      <AdviceNotice className="mt-auto" />
    </DashboardCard>
  );
}

/** D02: withdrawn against the yearly target; every figure and both bar shares are the API's. */
export function YearlyProgressTile() {
  const plan = usePlan();
  const s = plan.summary;
  if (plan.status === "no-target" || !s) {
    return (
      <DashboardCard
        title="Yearly progress"
        variant="label"
        aside={<span className="text-small">{plan.year}</span>}
      >
        <p className="font-medium">No yearly target set</p>
        <p className="text-small text-muted-foreground">
          The plan needs a yearly target to suggest monthly sales.
        </p>
        <div className="mt-auto">
          <Button asChild variant="outline" size="sm">
            <Link {...SETTINGS_LINK}>Set your yearly target</Link>
          </Button>
        </div>
      </DashboardCard>
    );
  }
  return (
    <KpiTile
      label="Yearly progress"
      labelSlot={<span className="text-small">{plan.year}</span>}
      value={
        <>
          {formatMoney(s.withdrawn_so_far)}{" "}
          <span className="text-small font-normal text-muted-foreground">
            of {formatMoney(s.target)}
          </span>
        </>
      }
    >
      {s.progress !== null && (
        <Progress
          aria-label="Withdrawn this year"
          max={100}
          value={toPlainNumber(toPercent(s.progress))}
          projected={
            s.projected_progress == null
              ? undefined
              : toPlainNumber(toPercent(s.projected_progress))
          }
        />
      )}
      <div className="tnum flex flex-wrap justify-between gap-x-3 text-small text-muted-foreground">
        {s.progress !== null && <span>Withdrawn {formatPercent(toPercent(s.progress), 0)}</span>}
        <span>
          Projected year-end{" "}
          <b className="font-medium text-foreground">{formatMoney(s.projected_year_end)}</b>
        </span>
      </div>
      <div className={tileFooterClass}>
        <span>
          {isZero(s.shortfall)
            ? "No shortfall: the projection reaches the target by year-end."
            : `${formatMoney(s.shortfall)} below target by year-end. The target is soft; no catch-up.`}
        </span>
      </div>
    </KpiTile>
  );
}

/** One suggested sale, two lines (D02): what to sell, then the limit and the proceeds. */
function SaleRow({
  sale,
  name,
  first,
  onRecord,
}: {
  sale: SuggestedSaleResponse;
  name: string;
  first: boolean;
  onRecord: (sale: SuggestedSaleResponse) => void;
}) {
  const shares = formatShares(sale.shares);
  return (
    <li className="flex items-center justify-between gap-3 border-t border-border pt-3">
      <div className="min-w-0">
        <b className="font-medium">
          Sell {shares} {shares === "1" ? "share" : "shares"} of {name}
        </b>
        <div className="tnum text-small text-muted-foreground">
          at limit <b className="font-semibold text-foreground">{formatPrice(sale.limit_price)}</b>{" "}
          · ≈ {formatMoney(sale.amount)}
        </div>
      </div>
      <Button
        aria-label={`Record sale of ${name}`}
        variant={first ? "default" : "outline"}
        onClick={() => onRecord(sale)}
      >
        {first && <Check aria-hidden="true" />}
        Record sale
      </Button>
    </li>
  );
}

/** D02: this month's suggested amount and sales, with Record sale one click away. */
export function MonthPlanTile() {
  const plan = usePlan();
  const symbols = useAllSymbols();
  const recording = useRecordSale();
  const name = (id: string) => symbols.find((s) => s.id === id)?.name ?? id;
  const month = plan.months?.find((m) => m.kind === "current");
  const selling = recording.selling;
  const title = "This month's plan";

  if (plan.status === "no-target") {
    return (
      <DashboardCard title={title}>
        <p className="text-small text-muted-foreground">
          A plan appears once you hold ETFs and have set a yearly target.
        </p>
      </DashboardCard>
    );
  }
  return (
    <DashboardCard
      title={title}
      titleNote={plan.plan_month ? `· ${formatMonth(`${plan.plan_month}-01`)}` : undefined}
      aside={
        <Link to="/withdrawal-plan" className={tileLinkClass}>
          Open withdrawal plan
        </Link>
      }
    >
      {!month ? (
        <p className="text-small text-muted-foreground">No plan for this month.</p>
      ) : (
        <>
          <div className="flex flex-wrap items-baseline gap-2">
            <span className="text-caption text-muted-foreground">Suggested amount</span>
            <span className="tnum text-xl font-semibold">
              {month.still_to_sell !== null ? `≈ ${formatMoney(month.still_to_sell)}` : "—"}
            </span>
            {plan.prices_stale && plan.prices_as_of && (
              <DataAgeBadge asOf={plan.prices_as_of} stale />
            )}
          </div>
          {recording.notice && <p role="status">{recording.notice}</p>}
          <ul className="flex flex-col gap-3">
            {month.sales.map((sale, i) => (
              <SaleRow
                key={sale.symbol_id}
                sale={sale}
                name={name(sale.symbol_id)}
                first={i === 0}
                onRecord={recording.start}
              />
            ))}
          </ul>
          {month.nothing_to_sell && <NothingToSell reason={month.nothing_to_sell} />}
        </>
      )}
      <AdviceNotice className="mt-auto" />
      {selling && (
        <TransactionFormSheet
          mode="add"
          lockedType="sell"
          initialValues={sheetValues(selling)}
          onSubmit={recording.submit}
          onClose={recording.close}
        />
      )}
    </DashboardCard>
  );
}
