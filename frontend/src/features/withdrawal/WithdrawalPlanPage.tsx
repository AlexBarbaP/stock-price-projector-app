import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "@tanstack/react-router";
import { CalendarDays, Settings } from "lucide-react";
import type { PlanMonthResponse, PlanResponse } from "@/api/generated";
import {
  getWithdrawalPlanOptions,
  getWithdrawalSettingsOptions,
  getWithdrawalYearOptions,
} from "@/api/generated/@tanstack/react-query.gen";
import { DataAgeBadge } from "@/components/DataAgeBadge";
import { EmptyState } from "@/components/EmptyState";
import { PageHeader } from "@/components/PageHeader";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { showToast } from "@/components/ui/sonner";
import { formatShares } from "@/lib/format";
import { TransactionFormSheet } from "@/features/wallet/TransactionFormSheet";
import { useAllSymbols } from "@/features/wallet/useAllSymbols";
import { BaselinePanel } from "./BaselinePanel";
import { LongevityPanel } from "./LongevityPanel";
import { MonthTable, type SymbolOf } from "./MonthTable";
import { SETTINGS_LINK } from "./PlanBits";
import { PlanHistory } from "./PlanHistory";
import { PlanProgress } from "./PlanProgress";
import { WhyAmount } from "./WhyAmount";
import { useRecordSale } from "./useRecordSale";
import { monthLongName } from "./text";

/** WP-01 to WP-03: the year, the rolling-plan note and the prices' age; history and settings. */
function PlanHeader({ plan }: { plan: PlanResponse | undefined }) {
  const ok = plan?.status === "ok";
  const asOf = plan?.prices_as_of ?? null;
  const meta = plan && (
    <>
      <span>{ok ? `${plan.year} · rolling plan to December` : String(plan.year)}</span>
      {ok && asOf !== null && (
        <>
          <span aria-hidden="true">·</span>
          <DataAgeBadge asOf={asOf} stale={plan.prices_stale === true} />
        </>
      )}
    </>
  );
  return (
    <PageHeader
      title="Withdrawal plan"
      meta={meta}
      actions={
        <>
          {ok && (
            <Button asChild variant="ghost">
              <a href="#history">Plan history</a>
            </Button>
          )}
          <Button asChild variant="outline">
            <Link {...SETTINGS_LINK}>
              <Settings aria-hidden="true" />
              Withdrawal settings
            </Link>
          </Button>
        </>
      }
    />
  );
}

/** WP-72: no yearly target, so no plan; the only thing below the header. */
function NoTarget() {
  return (
    <Card>
      <EmptyState
        icon={CalendarDays}
        title="Set a yearly withdrawal target to get a plan"
        description="The plan spreads your yearly target over the months left in the year, scales each month by valuation and suggests which ETFs to sell, how many shares and at what limit price."
        actions={
          <Button asChild>
            <Link {...SETTINGS_LINK}>Set yearly target</Link>
          </Button>
        }
        note="Opens Settings › Withdrawal. You can change the target any time."
        className="py-16"
      />
    </Card>
  );
}

/** WP-38: the outcomes heading over the baseline and longevity cards. */
function OutcomesHeading() {
  return (
    <div className="col-span-12 mt-2 flex flex-col gap-1">
      <h2 id="outcomes-heading" className="text-section-title">
        Plan outcomes
      </h2>
      <p className="text-[13px] text-muted-foreground">
        Is the approach working, and how long will the money last?
      </p>
    </div>
  );
}

/** Loading (no design, W15): skeleton cards in the designed grid. */
function PlanSkeleton() {
  return (
    <div
      role="status"
      aria-busy="true"
      aria-label="Loading plan"
      className="grid grid-cols-12 gap-4"
    >
      <Skeleton className="col-span-12 h-56 rounded-lg lg:col-span-8" />
      <Skeleton className="col-span-12 h-56 rounded-lg lg:col-span-4" />
      <Skeleton className="col-span-12 h-80 rounded-lg" />
    </div>
  );
}

/** WP-28: every ETF held is underpriced, so the month is skipped. */
function SkipThisMonth({ plan, month }: { plan: PlanResponse; month: PlanMonthResponse }) {
  return (
    <Alert tone="info" title="Skip this month" className="mb-4">
      Every ETF you hold is underpriced, so the plan suggests no sale in{" "}
      {monthLongName(month.month)}. Nothing is forced: the amount not sold is spread over the months
      left, and anything still short on 31 December is not carried into {plan.year + 1}.
    </Alert>
  );
}

/** D09: the Withdrawal plan. Every figure comes from the API; nothing is worked out here. */
export function WithdrawalPlanPage() {
  const query = useQuery(getWithdrawalPlanOptions());
  const symbols = useAllSymbols();
  const symbolOf: SymbolOf = (id) => {
    const s = symbols.find((x) => x.id === id);
    return s ? { name: s.name, isin: s.isin ?? null } : { name: id, isin: null };
  };
  const names = (id: string) => symbolOf(id).name;
  const plan = query.data;
  const ok = plan?.status === "ok";
  const settings = useQuery({ ...getWithdrawalSettingsOptions(), enabled: ok });
  const year = useQuery({
    ...getWithdrawalYearOptions({ path: { year: plan?.year ?? 0 } }),
    enabled: ok,
  });
  const current = plan?.months?.find((m) => m.kind === "current");
  const navigate = useNavigate();
  /** WP-70: the toast says what was saved and links to the wallet. */
  const announce = (sale: { symbol_id: string; shares: string }, pending: boolean) =>
    showToast({
      tone: "success",
      closable: true,
      title: pending
        ? "Sale recorded. The plan will update shortly."
        : "Sale recorded. Plan updated.",
      description: (
        <>
          {formatShares(sale.shares)} × {names(sale.symbol_id)} added to your wallet as a sell
          transaction.{" "}
          <a
            href="/wallet"
            className="mt-1 block text-primary underline underline-offset-2"
            onClick={(event) => {
              event.preventDefault();
              void navigate({ to: "/wallet" });
            }}
          >
            View in wallet
          </a>
        </>
      ),
    });
  const recording = useRecordSale({ onRecorded: announce });
  const sheet = recording.sheet;

  return (
    <>
      <PlanHeader plan={plan} />
      {query.isPending && <PlanSkeleton />}
      {query.isError && <Alert tone="error">Could not load the plan.</Alert>}
      {plan?.status === "no-target" && <NoTarget />}
      {ok && current?.nothing_to_sell === "portfolio-underpriced" && (
        <SkipThisMonth plan={plan} month={current} />
      )}
      {ok && (
        <div className="grid grid-cols-12 gap-4">
          <PlanProgress plan={plan} dividendsCount={year.data?.dividends_count} />
          {current && <WhyAmount plan={plan} month={current} scaling={settings.data?.scaling} />}
          <MonthTable plan={plan} symbolOf={symbolOf} onRecord={recording.start} />
          <PlanHistory symbolOf={symbolOf} />
          <OutcomesHeading />
          <BaselinePanel names={names} year={plan.year} />
          <LongevityPanel />
        </div>
      )}
      {sheet && (
        <TransactionFormSheet
          mode="add"
          lockedType="sell"
          {...sheet}
          onSubmit={recording.submit}
          onClose={recording.close}
        />
      )}
    </>
  );
}
