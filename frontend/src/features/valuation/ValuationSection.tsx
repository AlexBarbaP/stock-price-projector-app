import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { lazy, Suspense, useState } from "react";
import {
  getProjectionOptions,
  getSuggestedPeriodOptions,
} from "@/api/generated/@tanstack/react-query.gen";
import type { ModelId } from "@/api/generated";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { problemDetail } from "@/lib/problem";
import { BandsTable } from "./BandsTable";
import { ComparisonTable } from "./ComparisonTable";
import { ADVICE_NOTICE, MODEL_TOKEN } from "./labels";
import { ValuationControls, type PeriodChoice, type SellWindow } from "./ValuationControls";
import { ValuationSummary } from "./ValuationSummary";
import { DataAge } from "./DataAge";

const ProjectionChart = lazy(() => import("./ProjectionChart"));

/** Request inputs from the owner's choices; the key follows them. */
function projectionQuery(window: SellWindow, choice: PeriodChoice | null) {
  return {
    window: window.amount,
    window_unit: window.unit,
    ...(choice?.kind === "preset" ? { period: choice.preset } : {}),
    ...(choice?.kind === "custom" ? { from: choice.from, to: choice.to } : {}),
  };
}

/** D08: valuation for one Symbol. Every figure comes from the API; nothing is computed here. */
export function ValuationSection({ symbolId, stale }: { symbolId: string; stale: boolean }) {
  const [window, setWindow] = useState<SellWindow>({ amount: 1, unit: "months" });
  const [choice, setChoice] = useState<PeriodChoice | null>(null);
  const [hidden, setHidden] = useState<ModelId[]>([]);
  const [asTable, setAsTable] = useState(false);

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
  const modelNames = Object.fromEntries((p?.models ?? []).map((m) => [m.model, m.model_name]));
  const warnings = recalculating
    ? []
    : [
        ...(p?.target_source.notices.map((n) => n.text) ?? []),
        ...(p?.models.flatMap((m) => m.warnings.map((w) => w.text)) ?? []),
      ];
  const toggle = (model: ModelId) =>
    setHidden((h) => (h.includes(model) ? h.filter((x) => x !== model) : [...h, model]));

  return (
    <div className="flex flex-col gap-6">
      <ValuationControls
        window={window}
        onWindow={(w) => {
          setWindow(w);
          setChoice(null);
        }}
        suggested={suggested.data?.period ?? null}
        choice={choice}
        onChoice={setChoice}
      />

      {projection.isError && (
        <p role="alert" className="text-sm text-destructive">
          {problemDetail(projection.error)}
        </p>
      )}
      {!p && projection.isPending && <Skeleton className="h-32 w-full" />}

      {p && (
        <>
          {!recalculating && <DataAge seconds={p.data_age_seconds} stale={stale} />}
          {warnings.length > 0 && (
            <ul className="flex flex-col gap-1 text-sm text-status-warning-text">
              {warnings.map((text) => (
                <li
                  key={text}
                  className="rounded-md border border-status-warning-border bg-status-warning-subtle px-3 py-1.5"
                >
                  {text}
                </li>
              ))}
            </ul>
          )}
          {recalculating ? (
            <div role="group" aria-label="Recalculating valuation">
              <Skeleton className="h-32 w-full" />
            </div>
          ) : (
            <ValuationSummary projection={p} />
          )}

          <section aria-label="Projection chart" className="flex flex-col gap-2">
            <div className="flex flex-wrap items-center gap-4">
              {p.models.map((m) => (
                <label key={m.model} className="flex items-center gap-1.5 text-sm">
                  <input
                    type="checkbox"
                    checked={!hidden.includes(m.model)}
                    onChange={() => toggle(m.model)}
                  />
                  <span
                    aria-hidden
                    className="inline-block h-2.5 w-2.5 rounded-sm"
                    style={{ background: `var(--${MODEL_TOKEN[m.model]})` }}
                  />
                  {m.model_name}
                </label>
              ))}
              <Button
                variant="secondary"
                aria-pressed={asTable}
                className="ml-auto"
                onClick={() => setAsTable((v) => !v)}
              >
                Show as table
              </Button>
            </div>
            {recalculating ? (
              <Skeleton className="h-96 w-full" />
            ) : asTable ? (
              <BandsTable
                bands={p.bands.filter((b) => b.model === null || !hidden.includes(b.model))}
                modelNames={modelNames}
              />
            ) : (
              <Suspense fallback={<Skeleton className="h-96 w-full" />}>
                <ProjectionChart
                  history={p.history}
                  bands={p.bands}
                  hidden={hidden}
                  modelNames={modelNames}
                />
              </Suspense>
            )}
          </section>

          {recalculating ? (
            <Skeleton className="h-48 w-full" />
          ) : (
            <ComparisonTable projection={p} />
          )}
        </>
      )}

      <p className="text-sm text-muted-foreground">{ADVICE_NOTICE}</p>
    </div>
  );
}
