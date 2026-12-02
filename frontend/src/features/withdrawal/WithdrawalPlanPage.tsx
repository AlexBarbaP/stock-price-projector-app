import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import { Settings } from "lucide-react";
import type { PlanMonthResponse, PlanResponse } from "@/api/generated";
import {
  getNextYearPreviewOptions,
  getWithdrawalPlanOptions,
  getWithdrawalSettingsOptions,
  listWithdrawalYearsOptions,
  getWithdrawalYearOptions,
} from "@/api/generated/@tanstack/react-query.gen";
import { DataAgeBadge } from "@/components/DataAgeBadge";
import { PageHeader } from "@/components/PageHeader";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { SegmentedControl } from "@/components/ui/segmented-control";
import { Skeleton } from "@/components/ui/skeleton";
import { TransactionFormSheet } from "@/features/wallet/TransactionFormSheet";
import { useAllSymbols } from "@/features/wallet/useAllSymbols";
import { BaselinePanel } from "./BaselinePanel";
import { LongevityPanel } from "./LongevityPanel";
import { NextYearPreview } from "./NextYearPreview";
import { MonthTable, type SymbolOf } from "./MonthTable";
import { NoTargetState, SETTINGS_LINK } from "./PlanBits";
import { PlanHistory } from "./PlanHistory";
import { PlanProgress } from "./PlanProgress";
import { WhyAmount } from "./WhyAmount";
import { useRecordSale } from "./useRecordSale";
import { useSaleToast } from "./useSaleToast";
import { monthLongName } from "./text";

/** WP-01 to WP-03: the year, the rolling-plan note and the prices' age; history and settings. */
function PlanHeader({ plan, yearLine }: { plan: PlanResponse | undefined; yearLine?: string }) {
  const ok = plan?.status === "ok";
  const asOf = plan?.prices_as_of ?? null;
  const meta = yearLine ? (
    <span>{yearLine}</span>
  ) : (
    plan && (
      <>
        <span>{ok ? `${plan.year} · rolling plan to December` : String(plan.year)}</span>
        {ok && asOf !== null && (
          <>
            <span aria-hidden="true">·</span>
            <DataAgeBadge asOf={asOf} stale={plan.prices_stale === true} />
          </>
        )}
      </>
    )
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
    <NoTargetState
      title="Set a yearly withdrawal target to get a plan"
      description="The plan spreads your yearly target over the months left in the year, scales each month by valuation and suggests which ETFs to sell, how many shares and at what limit price."
    />
  );
}

/** WP-38: the outcomes heading over the baseline and longevity cards. */
function OutcomesHeading() {
  return (
    <div className="col-span-12 mt-2 flex flex-col gap-1">
      <h2 id="outcomes-heading" className="text-section-title">
        Plan outcomes
      </h2>
      <p className="text-small text-muted-foreground">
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

type PlanView = "next-year" | undefined;

/** No design (W15): this year and next year, the years as the API names them (never the clock). */
function YearSwitcher({
  view,
  onViewChange,
  nextYear,
}: {
  view: PlanView;
  onViewChange: (view: PlanView) => void;
  /** The year the preview card shows, once loaded: it wins over the years list so both agree. */
  nextYear?: number;
}) {
  const years = useQuery(listWithdrawalYearsOptions()).data;
  const next = years?.years[1];
  if (!years || next === undefined) return null;
  return (
    <SegmentedControl
      aria-label="Plan year"
      className="mb-4"
      options={[
        { value: "this-year", label: String(years.current) },
        { value: "next-year", label: String(nextYear ?? next) },
      ]}
      value={view ?? "this-year"}
      onValueChange={(v) => onViewChange(v === "next-year" ? "next-year" : undefined)}
    />
  );
}

/** The next-year tab: its header, the switcher and the preview agree on the preview's year. */
function NextYearView({ onViewChange }: { onViewChange: (view: PlanView) => void }) {
  const year = useQuery(getNextYearPreviewOptions()).data?.year;
  return (
    <>
      <PlanHeader
        plan={undefined}
        yearLine={year === undefined ? undefined : `${year} · monthly preview`}
      />
      <YearSwitcher view="next-year" onViewChange={onViewChange} nextYear={year} />
      <NextYearPreview />
    </>
  );
}

/** D09: the Withdrawal plan, behind a switcher between this year's plan and the next-year preview. */
export function WithdrawalPlanPage({
  view,
  onViewChange,
}: {
  view?: PlanView;
  onViewChange?: (view: PlanView) => void;
}) {
  const change = onViewChange ?? (() => undefined);
  if (view === "next-year") return <NextYearView onViewChange={change} />;
  return <ThisYearPlan switcher={<YearSwitcher view={view} onViewChange={change} />} />;
}

/** D09: this year's plan. Every figure comes from the API; nothing is worked out here. */
function ThisYearPlan({ switcher }: { switcher: ReactNode }) {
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
  const recording = useRecordSale({ onRecorded: useSaleToast(names) });
  const sheet = recording.sheet;

  return (
    <>
      <PlanHeader plan={plan} />
      {switcher}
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
