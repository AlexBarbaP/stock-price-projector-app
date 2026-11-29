import type {
  ModelId,
  PeriodPreset,
  ProjectionResponse,
  SellWindowResponse,
  WindowUnitParam,
} from "@/api/generated";
import { formatDate } from "@/lib/format";

export const WINDOW_UNITS: { value: WindowUnitParam; label: string }[] = [
  { value: "weeks", label: "weeks" },
  { value: "months", label: "months" },
  { value: "years", label: "years" },
];

export const PERIOD_PRESETS: { value: PeriodPreset; label: string }[] = [
  { value: "6M", label: "6M" },
  { value: "1Y", label: "1Y" },
  { value: "3Y", label: "3Y" },
  { value: "5Y", label: "5Y" },
  { value: "10Y", label: "10Y" },
  { value: "MAX", label: "Max" },
];

/** A preset as the owner reads it ("Max", not the API's "MAX"). */
export const periodLabel = (preset: PeriodPreset) =>
  PERIOD_PRESETS.find((p) => p.value === preset)?.label ?? preset;

/** The analysis period the projection used: its preset, or the custom dates. */
export const periodText = (p: ProjectionResponse) =>
  p.period_preset
    ? periodLabel(p.period_preset)
    : `${formatDate(p.period.start)} to ${formatDate(p.period.end)}`;

const singular = (unit: WindowUnitParam) => unit.slice(0, -1);

/** "3-month", as in "a 3-month sell window". */
export const windowPhrase = (w: SellWindowResponse) => `${w.amount}-${singular(w.unit)}`;

/** "3 months" or "1 month", as in "within 3 months". */
export const windowText = (w: SellWindowResponse) =>
  `${w.amount} ${w.amount === 1 ? singular(w.unit) : w.unit}`;

export { LABEL_TEXT } from "@/components/ValuationLabelBadge";

/** The design token of each model's colour (D08); read it with cssToken for a chart, var() for markup. */
export const MODEL_TOKEN: Record<ModelId, string> = {
  trend_channel: "model-trend-channel",
  monte_carlo: "model-monte-carlo",
  record_high: "model-record-high",
  technical: "model-technical",
};

/** The target source's colour token. */
export const TARGET_TOKEN = "model-consensus";

/** Each model's name as the backend writes it (`ModelId.display_name`; Grill Decision 20). */
export const MODEL_NAME: Record<ModelId, string> = {
  trend_channel: "Log-linear trend channel",
  monte_carlo: "Monte Carlo (GBM)",
  record_high: "Record high / drawdown",
  technical: "Technical indicators",
};

export { formatScore } from "@/lib/format";

/**
 * Name of what the targets come from, as the API reports it. N counts every model the API lists
 * in the consensus (Grill Decision 23); a default model that fell back is "(fallback)" (VA-32).
 */
export function sourceName(p: ProjectionResponse): string {
  const fromConsensus = p.target_source.notices.some((n) => n.kind === "targets_from_consensus");
  const model = p.models.find((m) => m.model === p.target_source.default_model);
  if (model && !fromConsensus) return model.model_name;
  const consensus = `Consensus of ${p.consensus.models_used.length} models`;
  return model ? `${consensus} (fallback)` : consensus;
}

/** The API's target source summary as a sentence of its own (first letter upper case). */
export const summarySentence = (summary: string) =>
  summary.charAt(0).toUpperCase() + summary.slice(1);

export { ADVICE_NOTICE } from "@/components/AdviceNotice";
