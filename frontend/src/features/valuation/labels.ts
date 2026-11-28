import type {
  ModelId,
  ProjectionResponse,
  PeriodPreset,
  ValuationLabel,
  WindowUnitParam,
} from "@/api/generated";

/** D08: window presets the owner can pick; the API takes the amount and unit. */
export const WINDOW_PRESETS: { label: string; amount: number; unit: WindowUnitParam }[] = [
  { label: "1M", amount: 1, unit: "months" },
  { label: "3M", amount: 3, unit: "months" },
  { label: "6M", amount: 6, unit: "months" },
  { label: "1Y", amount: 1, unit: "years" },
  { label: "2Y", amount: 2, unit: "years" },
  { label: "5Y", amount: 5, unit: "years" },
];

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

export const LABEL_TEXT: Record<ValuationLabel, string> = {
  overpriced: "Overpriced",
  on_price: "On price",
  underpriced: "Underpriced",
};

/** The design token of each model's colour (D08); read it with cssToken for a chart, var() for markup. */
export const MODEL_TOKEN: Record<ModelId, string> = {
  trend_channel: "model-trend-channel",
  monte_carlo: "model-monte-carlo",
  record_high: "model-record-high",
  technical: "model-technical",
};

/** D00: a negative number shows the true minus sign (U+2212). */
export const formatScore = (score: number) =>
  score > 0 ? `+${score}` : String(score).replace("-", "−");

/** Name of what the targets come from, as the API reports it. */
export function sourceName(p: ProjectionResponse): string {
  const fromConsensus = p.target_source.notices.some((n) => n.kind === "targets_from_consensus");
  const model = p.models.find((m) => m.model === p.target_source.default_model);
  if (model && !fromConsensus) return `Default model: ${model.model_name}`;
  const consensus = `Consensus of ${p.consensus.models_used.length} models`;
  return model ? `${consensus} (fallback from ${model.model_name})` : consensus;
}

export const ADVICE_NOTICE = "Estimates based on historical prices, not investment advice.";
