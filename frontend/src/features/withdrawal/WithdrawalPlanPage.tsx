import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Settings } from "lucide-react";
import type { PlanMonthResponse, PlanResponse } from "@/api/generated";
import {
  getWithdrawalPlanOptions,
  getWithdrawalSettingsOptions,
  getWithdrawalYearOptions,
} from "@/api/generated/@tanstack/react-query.gen";
import { DataAgeBadge } from "@/components/DataAgeBadge";
import { PageHeader } from "@/components/PageHeader";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { TransactionFormSheet } from "@/features/wallet/TransactionFormSheet";
import { useAllSymbols } from "@/features/wallet/useAllSymbols";
import { BaselinePanel } from "./BaselinePanel";
import { LongevityPanel } from "./LongevityPanel";
import { MonthTable, type SymbolOf } from "./MonthTable";
import { SETTINGS_LINK } from "./PlanBits";
import { PlanHistory } from "./PlanHistory";
import { PlanProgress } from "./PlanProgress";
import { WhyAmount } from "./WhyAmount";
import { sheetValues, useRecordSale } from "./useRecordSale";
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

function NoTarget() {
  return (
    <Card>
      <CardContent>
        <p className="font-medium">Set a yearly withdrawal target to get a plan.</p>
        <p className="mt-2 text-sm">
          <Link {...SETTINGS_LINK} className="text-primary underline">
            Set a target in Settings
          </Link>
        </p>
      </CardContent>
    </Card>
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
  const recording = useRecordSale();
  const selling = recording.selling;
  const notice = recording.notice;

  return (
    <>
      <PlanHeader plan={plan} />
      {query.isPending && <PlanSkeleton />}
      {query.isError && <Alert tone="error">Could not load the plan.</Alert>}
      {notice && (
        <p role="status" className="mb-4 rounded-md border bg-card p-3 text-sm">
          {notice}
        </p>
      )}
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
        </div>
      )}
      {plan && <BaselinePanel names={names} year={plan.year} />}
      {plan && <LongevityPanel />}
      {selling && (
        <TransactionFormSheet
          mode="add"
          lockedType="sell"
          initialValues={sheetValues(selling)}
          onSubmit={recording.submit}
          onClose={recording.close}
        />
      )}
    </>
  );
}
