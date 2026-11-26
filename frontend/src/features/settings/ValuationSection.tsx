import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import {
  getValuationSettingsOptions,
  getValuationSettingsQueryKey,
  updateValuationSettingsMutation,
} from "@/api/generated/@tanstack/react-query.gen";
import type {
  ModelId,
  PeriodPreset,
  ValidationProblem,
  ValuationSettingsBody,
  ValuationSettingsResponse,
} from "@/api/generated";
import { FormField } from "@/components/FormField";
import { Button } from "@/components/ui/button";
import { invalidateOperations } from "@/features/wallet/ledgerViews";
import { problemDetail } from "@/lib/problem";
import { SettingsSaved } from "./SettingsSaved";

const NUMBER_MESSAGE = "Enter a number such as 2,5";
const MODELS: { id: ModelId; name: string }[] = [
  { id: "trend_channel", name: "Trend channel" },
  { id: "monte_carlo", name: "Monte Carlo" },
  { id: "record_high", name: "Record high" },
  { id: "technical", name: "Technical" },
];
const PERIODS: PeriodPreset[] = ["6M", "1Y", "3Y", "5Y", "10Y", "MAX"];

/** Form state: every number is text so the owner can type a decimal comma. */
type Form = {
  defaultModel: ModelId | null;
  numbers: Record<string, string>;
  periods: string[];
  longer: PeriodPreset;
};

const text = (value: number) => String(value).replace(".", ",");

function toForm(s: ValuationSettingsResponse): Form {
  const numbers: Record<string, string> = {};
  for (const [k, v] of Object.entries(s.weights)) numbers[`weights.${k}`] = text(v);
  for (const [k, v] of Object.entries(s.min_points)) numbers[`min_points.${k}`] = text(v);
  numbers["thresholds.lower"] = text(s.thresholds.lower);
  numbers["thresholds.upper"] = text(s.thresholds.upper);
  numbers["parameters.trend_channel_k"] = text(s.parameters.trend_channel_k);
  numbers["parameters.monte_carlo_paths"] = text(s.parameters.monte_carlo_paths);
  for (const [k, v] of Object.entries(s.parameters.technical)) {
    numbers[`parameters.technical.${k}`] = text(v);
  }
  s.period_rule.steps.forEach((step, i) => {
    numbers[`period_rule.steps.${i}.max_days`] = text(step.max_days);
  });
  return {
    defaultModel: s.default_model,
    numbers,
    periods: s.period_rule.steps.map((step) => step.period),
    longer: s.period_rule.longer,
  };
}

const parse = (value: string): number | null => {
  const t = value.trim().replace(",", ".");
  return /^-?(\d+\.?\d*|\.\d+)$/.test(t) ? Number(t) : null;
};

/** Builds the full document, or the keys whose text is not a number. */
function toBody(
  form: Form,
  original: ValuationSettingsResponse,
): { body: ValuationSettingsBody } | { refused: string[] } {
  const refused: string[] = [];
  const n = (key: string) => {
    const value = parse(form.numbers[key] ?? "");
    if (value === null) refused.push(key);
    return value ?? 0;
  };
  const body: ValuationSettingsBody = {
    default_model: form.defaultModel,
    weights: {
      trend_channel: n("weights.trend_channel"),
      monte_carlo: n("weights.monte_carlo"),
      record_high: n("weights.record_high"),
      technical: n("weights.technical"),
    },
    thresholds: { lower: n("thresholds.lower"), upper: n("thresholds.upper") },
    parameters: {
      trend_channel_k: n("parameters.trend_channel_k"),
      monte_carlo_paths: n("parameters.monte_carlo_paths"),
      technical: {
        bollinger_length: n("parameters.technical.bollinger_length"),
        bollinger_width: n("parameters.technical.bollinger_width"),
        rsi_length: n("parameters.technical.rsi_length"),
        moving_average_length: n("parameters.technical.moving_average_length"),
      },
    },
    period_rule: {
      steps: original.period_rule.steps.map((_, i) => ({
        max_days: n(`period_rule.steps.${i}.max_days`),
        period: form.periods[i] as PeriodPreset,
      })),
      longer: form.longer,
    },
    min_points: {
      trend_channel: n("min_points.trend_channel"),
      monte_carlo: n("min_points.monte_carlo"),
      record_high: n("min_points.record_high"),
      technical: n("min_points.technical"),
    },
  };
  return refused.length > 0 ? { refused } : { body };
}

/** Field messages keyed by the body path ("thresholds.lower"); anything else is a form message. */
function apiProblems(error: unknown): { fields: Record<string, string>; form?: string } {
  const problem = error as ValidationProblem | null;
  if (!problem) return { fields: {} };
  if (Array.isArray(problem.errors) && problem.errors.length > 0) {
    const fields: Record<string, string> = {};
    for (const e of problem.errors) fields[e.loc.filter((p) => p !== "body").join(".")] ??= e.msg;
    return { fields };
  }
  return { fields: {}, form: problemDetail(error) };
}

function ValuationForm({ settings }: { settings: ValuationSettingsResponse }) {
  const queryClient = useQueryClient();
  const [form, setForm] = useState(() => toForm(settings));
  const [saved, setSaved] = useState(false);
  const [refused, setRefused] = useState<string[]>([]);
  const save = useMutation({
    ...updateValuationSettingsMutation(),
    onSuccess: async (data) => {
      queryClient.setQueryData(getValuationSettingsQueryKey(), data);
      await invalidateOperations(queryClient, ["getProjection", "getSuggestedPeriod"]);
      setSaved(true);
    },
  });
  const api = apiProblems(save.error);
  const consensus = form.defaultModel === null;

  const errorOf = (key: string) => (refused.includes(key) ? NUMBER_MESSAGE : api.fields[key]);
  const shown = new Set<string>(Object.keys(form.numbers));
  if (!consensus) MODELS.forEach((m) => shown.delete(`weights.${m.id}`));
  const stray = Object.entries(api.fields)
    .filter(([key]) => !shown.has(key))
    .map(([key, msg]) => (key ? `${key.replace(/[._]/g, " ")}: ${msg}` : msg));
  const formMessage = [api.form, ...stray].filter(Boolean).join(" ");

  const number = (key: string, label: string, hint?: string) => (
    <FormField
      key={key}
      label={label}
      hint={hint}
      inputMode="decimal"
      value={form.numbers[key] ?? ""}
      error={errorOf(key)}
      onChange={(e) => setForm({ ...form, numbers: { ...form.numbers, [key]: e.target.value } })}
    />
  );

  function submit(event: FormEvent) {
    event.preventDefault();
    setSaved(false);
    const result = toBody(form, settings);
    if ("refused" in result) {
      setRefused(result.refused);
      return;
    }
    setRefused([]);
    save.mutate({ body: result.body });
  }

  return (
    <form onSubmit={submit} className="mt-4 flex max-w-xl flex-col gap-6">
      <fieldset className="flex flex-col gap-3">
        <legend className="text-sm font-medium">Target source</legend>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="radio"
            name="target-source"
            checked={consensus}
            onChange={() => setForm({ ...form, defaultModel: null })}
          />
          Consensus
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="radio"
            name="target-source"
            checked={!consensus}
            onChange={() =>
              setForm({ ...form, defaultModel: form.defaultModel ?? "trend_channel" })
            }
          />
          Default model
        </label>
        {consensus ? (
          <div className="grid grid-cols-2 gap-3">
            {MODELS.map((m) =>
              number(
                `weights.${m.id}`,
                `Weight ${m.name}`,
                m.id === "monte_carlo" ? "Targets only, weight 0 in the score" : undefined,
              ),
            )}
          </div>
        ) : (
          <div className="flex flex-col gap-1.5">
            <label htmlFor="default-model" className="text-sm font-medium">
              Model
            </label>
            <select
              id="default-model"
              className="h-9 rounded-md border bg-transparent px-3 text-sm"
              value={form.defaultModel ?? ""}
              onChange={(e) => setForm({ ...form, defaultModel: e.target.value as ModelId })}
            >
              {MODELS.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name}
                </option>
              ))}
            </select>
          </div>
        )}
      </fieldset>

      <fieldset className="grid grid-cols-2 gap-3">
        <legend className="text-sm font-medium">Label thresholds</legend>
        {number("thresholds.lower", "Lower threshold")}
        {number("thresholds.upper", "Upper threshold")}
      </fieldset>

      <fieldset className="flex flex-col gap-3">
        <legend className="text-sm font-medium">Suggested period</legend>
        {settings.period_rule.steps.map((_, i) => (
          <div key={i} className="grid grid-cols-2 items-end gap-3">
            {number(`period_rule.steps.${i}.max_days`, `Window up to (days) ${i + 1}`)}
            <select
              aria-label={`Period ${i + 1}`}
              className="h-9 rounded-md border bg-transparent px-3 text-sm"
              value={form.periods[i]}
              onChange={(e) =>
                setForm({
                  ...form,
                  periods: form.periods.map((p, j) => (j === i ? e.target.value : p)),
                })
              }
            >
              {PERIODS.map((p) => (
                <option key={p}>{p}</option>
              ))}
            </select>
          </div>
        ))}
        <label className="flex items-center gap-3 text-sm">
          Longer windows
          <select
            aria-label="Period for longer windows"
            className="h-9 rounded-md border bg-transparent px-3 text-sm"
            value={form.longer}
            onChange={(e) => setForm({ ...form, longer: e.target.value as PeriodPreset })}
          >
            {PERIODS.map((p) => (
              <option key={p}>{p}</option>
            ))}
          </select>
        </label>
      </fieldset>

      <fieldset className="grid grid-cols-2 gap-3">
        <legend className="text-sm font-medium">Model parameters</legend>
        {number("parameters.trend_channel_k", "Trend channel k")}
        {number("parameters.monte_carlo_paths", "Monte Carlo paths")}
        {number("parameters.technical.bollinger_length", "Bollinger length")}
        {number("parameters.technical.bollinger_width", "Bollinger width")}
        {number("parameters.technical.rsi_length", "RSI length")}
        {number("parameters.technical.moving_average_length", "Moving average length")}
      </fieldset>

      <fieldset className="grid grid-cols-2 gap-3">
        <legend className="text-sm font-medium">Minimum data points</legend>
        {MODELS.map((m) => number(`min_points.${m.id}`, `Minimum data points ${m.name}`))}
      </fieldset>

      {formMessage && (
        <p role="alert" className="text-sm text-destructive">
          {formMessage}
        </p>
      )}
      <Button type="submit" className="self-start" disabled={save.isPending}>
        {save.isPending ? "Saving…" : "Save"}
      </Button>
      <SettingsSaved open={saved} onClose={() => setSaved(false)} />
    </form>
  );
}

/** Settings → Valuation: Target source, Label thresholds, Period suggestion rule, model parameters. */
export function ValuationSection() {
  const settings = useQuery(getValuationSettingsOptions());
  return (
    <section aria-labelledby="valuation-settings">
      <h3 id="valuation-settings" className="text-base font-medium">
        Valuation
      </h3>
      {settings.isError ? (
        <p role="alert" className="mt-4 text-sm text-destructive">
          Could not load the Valuation settings.
        </p>
      ) : !settings.data ? (
        <p className="mt-4 text-sm text-muted-foreground">Loading…</p>
      ) : (
        <ValuationForm settings={settings.data} />
      )}
    </section>
  );
}
