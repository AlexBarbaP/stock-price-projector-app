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
  ValuationSettingsBody,
  ValuationSettingsResponse,
} from "@/api/generated";
import { FormField } from "@/components/FormField";
import { Button } from "@/components/ui/button";
import { invalidateOperations } from "@/features/wallet/ledgerViews";
import { parseDecimalInput } from "@/lib/decimal";
import { problemMessages, strayMessages } from "@/lib/problem";
import { SettingsSaved } from "./SettingsSaved";
import { toPlainNumber } from "@/lib/plainNumber";

const NUMBER_MESSAGE = "Enter a number such as 2,5";
const MODELS: { id: ModelId; name: string }[] = [
  { id: "trend_channel", name: "Trend channel" },
  { id: "monte_carlo", name: "Monte Carlo" },
  { id: "record_high", name: "Record high" },
  { id: "technical", name: "Technical" },
];
const PERIODS: PeriodPreset[] = ["6M", "1Y", "3Y", "5Y", "10Y", "MAX"];

/** Form state: every number is text so the owner can type a decimal comma. */
type Step = { maxDays: string; period: PeriodPreset };
type Form = {
  defaultModel: ModelId | null;
  numbers: Record<string, string>;
  steps: Step[];
  longer: PeriodPreset;
};

const text = (value: number) => String(value).replace(".", ",");

function toForm(s: ValuationSettingsResponse): Form {
  const numbers: Record<string, string> = {};
  // D02: Monte Carlo gives targets only, so its weight in the score is always shown as 0.
  for (const [k, v] of Object.entries(s.weights)) {
    numbers[`weights.${k}`] = k === "monte_carlo" ? "0" : text(v);
  }
  for (const [k, v] of Object.entries(s.min_points)) numbers[`min_points.${k}`] = text(v);
  numbers["thresholds.lower"] = text(s.thresholds.lower);
  numbers["thresholds.upper"] = text(s.thresholds.upper);
  numbers["parameters.trend_channel_k"] = text(s.parameters.trend_channel_k);
  numbers["parameters.monte_carlo_paths"] = text(s.parameters.monte_carlo_paths);
  for (const [k, v] of Object.entries(s.parameters.technical)) {
    numbers[`parameters.technical.${k}`] = text(v);
  }
  return {
    defaultModel: s.default_model,
    numbers,
    steps: s.period_rule.steps.map((step) => ({
      maxDays: text(step.max_days),
      period: step.period,
    })),
    longer: s.period_rule.longer,
  };
}

const parse = (value: string): number | null => {
  const text = parseDecimalInput(value);
  return text === null ? null : toPlainNumber(text);
};

/** Builds the full document, or the keys whose text is not a number. */
function toBody(form: Form): { body: ValuationSettingsBody } | { refused: string[] } {
  const refused: string[] = [];
  const read = (key: string, raw: string) => {
    const value = parse(raw);
    if (value === null) refused.push(key);
    return value ?? 0;
  };
  const n = (key: string) => read(key, form.numbers[key] ?? "");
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
      steps: form.steps.map((step, i) => ({
        max_days: read(stepKey(i), step.maxDays),
        period: step.period,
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

/** Human labels for whole-document errors, which have no field of their own in the form. */
const DOCUMENT_LABELS: Record<string, string> = {
  weights: "Weights",
  thresholds: "Thresholds",
  period_rule: "Suggested period",
};
const labelOfField = (key: string) =>
  DOCUMENT_LABELS[key] ??
  (key.split(".")[0] === "period_rule" ? "Suggested period" : key.replace(/[._]/g, " "));

const stepKey = (i: number) => `period_rule.steps.${i}.max_days`;

function ValuationForm({ settings }: { settings: ValuationSettingsResponse }) {
  const queryClient = useQueryClient();
  const [form, setForm] = useState(() => toForm(settings));
  const [saved, setSaved] = useState(false);
  const [refused, setRefused] = useState<string[]>([]);
  /** Fields edited since the last save: their old error no longer applies. */
  const [edited, setEdited] = useState<string[]>([]);
  const save = useMutation({
    ...updateValuationSettingsMutation(),
    onSuccess: async (data) => {
      queryClient.setQueryData(getValuationSettingsQueryKey(), data);
      await invalidateOperations(queryClient, [
        "getProjection",
        "getSuggestedPeriod",
        "listLabels",
        "getWithdrawalPlan",
        "listWithdrawalPlanHistory",
      ]);
      setSaved(true);
    },
  });
  const api = problemMessages(save.error, "path");
  const consensus = form.defaultModel === null;

  const errorOf = (key: string) =>
    refused.includes(key) ? NUMBER_MESSAGE : edited.includes(key) ? undefined : api.fields[key];
  const shown = new Set<string>(Object.keys(form.numbers));
  form.steps.forEach((_, i) => shown.add(stepKey(i)));
  if (!consensus) MODELS.forEach((m) => shown.delete(`weights.${m.id}`));
  const stray = strayMessages(
    Object.fromEntries(Object.entries(api.fields).filter(([key]) => !edited.includes(key))),
    shown,
    labelOfField,
  );
  const touch = (key: string) => {
    setEdited((keys) => (keys.includes(key) ? keys : [...keys, key]));
    setRefused((keys) => keys.filter((k) => k !== key));
  };
  const formMessage = [api.form, ...stray].filter(Boolean).join(" ");

  const number = (key: string, label: string, hint?: string, disabled?: boolean) => (
    <FormField
      key={key}
      label={label}
      hint={hint}
      inputMode="decimal"
      disabled={disabled}
      value={form.numbers[key] ?? ""}
      error={errorOf(key)}
      onChange={(e) => {
        touch(key);
        setForm({ ...form, numbers: { ...form.numbers, [key]: e.target.value } });
      }}
    />
  );

  const setStep = (i: number, patch: Partial<Step>) => {
    touch(stepKey(i));
    setForm({ ...form, steps: form.steps.map((s, j) => (j === i ? { ...s, ...patch } : s)) });
  };
  const removeStep = (i: number) => {
    // Later steps move up, so the errors held for their old positions no longer apply.
    setEdited((keys) => [...new Set([...keys, ...form.steps.map((_, j) => stepKey(j))])]);
    setRefused((keys) => keys.filter((k) => !k.startsWith("period_rule.steps.")));
    setForm({ ...form, steps: form.steps.filter((_, j) => j !== i) });
  };

  function submit(event: FormEvent) {
    event.preventDefault();
    setSaved(false);
    const result = toBody(form);
    if ("refused" in result) {
      setRefused(result.refused);
      return;
    }
    setRefused([]);
    setEdited([]);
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
                m.id === "monte_carlo",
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
        {form.steps.map((step, i) => (
          <div key={i} className="grid grid-cols-[1fr_1fr_auto] items-end gap-3">
            <FormField
              label={`Window up to (days) ${i + 1}`}
              inputMode="decimal"
              value={step.maxDays}
              error={errorOf(stepKey(i))}
              onChange={(e) => setStep(i, { maxDays: e.target.value })}
            />
            <select
              aria-label={`Period ${i + 1}`}
              className="h-9 rounded-md border bg-transparent px-3 text-sm"
              value={step.period}
              onChange={(e) => setStep(i, { period: e.target.value as PeriodPreset })}
            >
              {PERIODS.map((p) => (
                <option key={p}>{p}</option>
              ))}
            </select>
            <Button
              type="button"
              variant="secondary"
              aria-label={`Remove period step ${i + 1}`}
              onClick={() => removeStep(i)}
            >
              Remove
            </Button>
          </div>
        ))}
        <Button
          type="button"
          variant="secondary"
          className="self-start"
          onClick={() =>
            setForm({ ...form, steps: [...form.steps, { maxDays: "", period: "MAX" }] })
          }
        >
          Add period step
        </Button>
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
