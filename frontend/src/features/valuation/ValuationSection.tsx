import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import {
  getProjectionOptions,
  getSuggestedPeriodOptions,
} from "@/api/generated/@tanstack/react-query.gen";
import type { PeriodPreset } from "@/api/generated";
import { AdviceNotice } from "@/components/AdviceNotice";
import { Alert } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";
import { problemDetail } from "@/lib/problem";
import { ChartCard } from "./ChartCard";
import { ComparisonSkeleton, ComparisonTable } from "./ComparisonTable";
import { periodLabel } from "./labels";
import { FallbackAlert, FewDataAlert } from "./ValuationAlerts";
import { ValuationControls, type PeriodChoice, type SellWindow } from "./ValuationControls";
import { LimitCard, LimitCardSkeleton, ScoreCard, ScoreCardSkeleton } from "./ValuationSummary";

/** Request inputs from the owner's choices; the key follows them. */
function projectionQuery(window: SellWindow, choice: PeriodChoice | null) {
  return {
    window: window.amount,
    window_unit: window.unit,
    ...(choice?.kind === "preset" ? { period: choice.preset } : {}),
    ...(choice?.kind === "custom" ? { from: choice.from, to: choice.to } : {}),
  };
}

/** The period a request asks for, as the status line names it. */
function requested(choice: PeriodChoice | null, suggested: PeriodPreset | null): string | null {
  if (choice?.kind === "custom") return "custom dates";
  const preset = choice?.preset ?? suggested;
  return preset ? periodLabel(preset) : null;
}

/** The first load: the summary cards as skeletons (no design frame; built like recalculating). */
function FirstLoad() {
  return (
    <>
      <div role="group" aria-label="Loading valuation" className="grid gap-6 lg:grid-cols-12">
        <ScoreCardSkeleton />
        <LimitCardSkeleton />
      </div>
      <Skeleton className="h-[640px] w-full rounded-lg" />
    </>
  );
}

/**
 * D08: valuation for one Symbol, as cards: inputs, score beside limit price, "Price and targets",
 * "Model comparison", then the advice notice. Every figure comes from the API; nothing is computed
 * here.
 */
export function ValuationSection({ symbolId }: { symbolId: string }) {
  const [window, setWindow] = useState<SellWindow>({ amount: 3, unit: "months" });
  const [choice, setChoice] = useState<PeriodChoice | null>(null);

  const suggested = useQuery(
    getSuggestedPeriodOptions({ query: { window: window.amount, window_unit: window.unit } }),
  );
  const projection = useQuery({
    ...getProjectionOptions({
      path: { symbol_id: symbolId },
      query: projectionQuery(window, choice),
    }),
    placeholderData: keepPreviousData,
  });

  const p = projection.data;
  const recalculating = projection.isPlaceholderData;
  const suggestedPeriod = suggested.data?.period ?? null;

  return (
    <div className="flex flex-col gap-6">
      <ValuationControls
        window={window}
        onWindow={(w) => {
          setWindow(w);
          setChoice(null);
        }}
        suggested={suggestedPeriod}
        choice={choice}
        onChoice={setChoice}
        windowEnd={p?.window_end ?? null}
        updatingFor={recalculating ? requested(choice, suggestedPeriod) : null}
        alert={
          p &&
          !recalculating && <FewDataAlert projection={p} onUseSuggested={() => setChoice(null)} />
        }
      />

      {projection.isError && <Alert tone="error">{problemDetail(projection.error)}</Alert>}
      {!p && projection.isPending && <FirstLoad />}

      {p && (
        <>
          {!recalculating && <FallbackAlert projection={p} />}
          <div className="grid items-stretch gap-6 lg:grid-cols-12">
            {recalculating ? (
              <>
                <ScoreCardSkeleton />
                <LimitCardSkeleton />
              </>
            ) : (
              <>
                <ScoreCard projection={p} />
                <LimitCard projection={p} />
              </>
            )}
          </div>
          <ChartCard projection={p} recalculating={recalculating} />
          {recalculating ? (
            <ComparisonSkeleton projection={p} />
          ) : (
            <ComparisonTable projection={p} />
          )}
        </>
      )}

      <AdviceNotice />
    </div>
  );
}
