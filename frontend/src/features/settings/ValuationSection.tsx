import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import {
  getValuationSettingsOptions,
  getValuationSettingsQueryKey,
  resetValuationSettingsMutation,
  updateValuationSettingsMutation,
} from "@/api/generated/@tanstack/react-query.gen";
import type {
  ModelId,
  PeriodPreset,
  ValuationSettingsBody,
  ValuationSettingsResponse,
} from "@/api/generated";
import { Field, FormField } from "@/components/FormField";
import { ThresholdsGauge } from "@/components/ValuationGauge";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { RadioCard, RadioGroup } from "@/components/ui/radio-group";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableFooter,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { MODEL_TOKEN, PERIOD_PRESETS } from "@/features/valuation/labels";
import { invalidateOperations } from "@/features/wallet/ledgerViews";
import { parseDecimalInput } from "@/lib/decimal";
import { formatNumber, formatRatio, formatScore } from "@/lib/format";
import { parseSignedIntegerInput } from "@/lib/integer";
import { toPlainNumber } from "@/lib/plainNumber";
import { problemMessages, strayMessages } from "@/lib/problem";
import {
  ActionRow,
  FieldError,
  Divider,
  Fieldset,
  NUMBER_MESSAGE,
  NothingSaved,
  SectionCard,
  SectionLoadError,
  SectionLoading,
  showSettingsSaved,
} from "./SettingsLayout";

const MODELS: ModelId[] = ["trend_channel", "monte_carlo", "record_high", "technical"];
const THRESHOLDS = ["thresholds.upper", "thresholds.lower"];
/** Projections, labels and the plan read these settings; a save or reset refetches them. */
const DEPENDENT_QUERIES = [
  "getProjection",
  "getSuggestedPeriod",
  "listLabels",
  "getWithdrawalPlan",
  "listWithdrawalPlanHistory",
];

/** Form state: every number is text so the owner can type a decimal comma. */
type Form = {
  consensus: boolean;
  /** The Default model select; kept while Consensus is chosen. */
  model: ModelId;
  numbers: Record<string, string>;
  /** One period per step of the stored rule; the bounds are fixed (ST-24). */
  periods: PeriodPreset[];
  longer: PeriodPreset;
};

function toForm(s: ValuationSettingsResponse): Form {
  const numbers: Record<string, string> = {};
  for (const m of MODELS) {
    numbers[`weights.${m}`] = formatNumber(toPlainNumber(s.weights[m]));
    numbers[`min_points.${m}`] = formatNumber(s.min_points[m]);
  }
  numbers["thresholds.lower"] = formatScore(s.thresholds.lower);
  numbers["thresholds.upper"] = formatScore(s.thresholds.upper);
  const p = s.parameters;
  numbers["parameters.trend_channel_k"] = formatNumber(p.trend_channel_k, 1);
  numbers["parameters.monte_carlo_paths"] = formatNumber(p.monte_carlo_paths);
  numbers["parameters.technical.bollinger_length"] = formatNumber(p.technical.bollinger_length);
  numbers["parameters.technical.bollinger_width"] = formatNumber(p.technical.bollinger_width, 1);
  numbers["parameters.technical.rsi_length"] = formatNumber(p.technical.rsi_length);
  numbers["parameters.technical.moving_average_length"] = formatNumber(
    p.technical.moving_average_length,
  );
  return {
    consensus: s.default_model === null,
    model: s.default_model ?? "trend_channel",
    numbers,
    periods: s.period_rule.steps.map((step) => step.period),
    longer: s.period_rule.longer,
  };
}

const parseNumber = (value: string): number | null => {
  const text = parseDecimalInput(value);
  return text === null ? null : toPlainNumber(text);
};

/** Builds the full document, or the keys whose text is not a number. */
function toBody(
  form: Form,
  stored: ValuationSettingsResponse,
): { body: ValuationSettingsBody } | { refused: string[] } {
  const refused: string[] = [];
  const n = (key: string) => {
    const raw = form.numbers[key] ?? "";
    const value = THRESHOLDS.includes(key) ? parseSignedIntegerInput(raw) : parseNumber(raw);
    if (value === null) refused.push(key);
    return value ?? 0;
  };
  const perModel = (prefix: string) =>
    Object.fromEntries(MODELS.map((m) => [m, n(`${prefix}.${m}`)])) as Record<ModelId, number>;
  /** A weight goes as the decimal text typed, never through a number (stored exactly as entered). */
  const weights = Object.fromEntries(
    MODELS.map((m) => {
      const text = parseDecimalInput(form.numbers[`weights.${m}`] ?? "");
      if (text === null) refused.push(`weights.${m}`);
      return [m, text ?? "0"];
    }),
  ) as Record<ModelId, string>;
  const body: ValuationSettingsBody = {
    default_model: form.consensus ? null : form.model,
    weights,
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
      steps: stored.period_rule.steps.map((step, i) => ({
        max_days: step.max_days,
        period: form.periods[i] ?? step.period,
      })),
      longer: form.longer,
    },
    min_points: perModel("min_points"),
  };
  return refused.length > 0 ? { refused } : { body };
}

/** The weights typed, in hundredths of a percent; null while a field is not a number. */
function typedWeightCents(form: Form): number | null {
  let total = 0;
  for (const m of MODELS) {
    const text = parseDecimalInput(form.numbers[`weights.${m}`] ?? "");
    if (text === null) return null;
    total += Math.round(toPlainNumber(text) * 100);
  }
  return total;
}

const WEIGHTS_TOTAL_CENTS = 10_000;

/** Human labels for errors with no field of their own in the form. */
const DOCUMENT_LABELS: Record<string, string> = {
  weights: "Consensus weights",
  thresholds: "Label thresholds",
  period_rule: "Suggested analysis period",
};
type ModelNames = ValuationSettingsResponse["model_names"];

const labelOfField = (key: string, names: ModelNames) => {
  const [head = "", model = ""] = key.split(".");
  if (head === "min_points") return `Minimum data points ${names[model as ModelId] ?? model}`;
  return DOCUMENT_LABELS[head] ?? key.replace(/[._]/g, " ");
};

async function refreshDependents(queryClient: QueryClient, data: ValuationSettingsResponse) {
  queryClient.setQueryData(getValuationSettingsQueryKey(), data);
  await invalidateOperations(queryClient, DEPENDENT_QUERIES);
}

function Swatch({ model }: { model: ModelId }) {
  return (
    <span
      aria-hidden="true"
      className="size-2.5 shrink-0 rounded-[2px]"
      style={{ background: `var(--${MODEL_TOKEN[model]})` }}
    />
  );
}

function ValuationForm({
  settings,
  onReset,
}: {
  settings: ValuationSettingsResponse;
  onReset: () => void;
}) {
  const queryClient = useQueryClient();
  const [form, setForm] = useState(() => toForm(settings));
  const [refused, setRefused] = useState<string[]>([]);
  /** Fields edited since the last save: their old error no longer applies. */
  const [edited, setEdited] = useState<string[]>([]);
  const save = useMutation({
    ...updateValuationSettingsMutation(),
    onSuccess: async (data) => {
      await refreshDependents(queryClient, data);
      showSettingsSaved("Valuation");
    },
  });
  const reset = useMutation({
    ...resetValuationSettingsMutation(),
    onSuccess: async (data) => {
      await refreshDependents(queryClient, data);
      onReset();
      showSettingsSaved("Valuation");
    },
  });
  const names = settings.model_names;
  const api = problemMessages(save.error, "path");
  const liveApi = Object.fromEntries(
    Object.entries(api.fields).filter(([key]) => !edited.includes(key)),
  );
  const errorOf = (key: string) => (refused.includes(key) ? NUMBER_MESSAGE : liveApi[key]);
  const shown = new Set<string>(Object.keys(form.numbers));
  const stray = strayMessages(liveApi, shown, (key) => labelOfField(key, names));
  const fieldErrors = [...shown].filter((key) => errorOf(key) !== undefined).length;
  const formMessage = [api.form, ...stray].filter(Boolean).join(" ");

  const touch = (key: string) => {
    setEdited((keys) => (keys.includes(key) ? keys : [...keys, key]));
    setRefused((keys) => keys.filter((k) => k !== key));
  };
  const setNumber = (key: string, value: string) => {
    touch(key);
    setForm((f) => ({ ...f, numbers: { ...f.numbers, [key]: value } }));
  };
  const field = (key: string, label: string, hint?: string, className?: string) => (
    <FormField
      label={label}
      hint={hint}
      inputMode="decimal"
      numeric
      className={className}
      value={form.numbers[key] ?? ""}
      error={errorOf(key)}
      onChange={(e) => setNumber(key, e.target.value)}
    />
  );

  /** The gauge follows the thresholds being typed; the stored ones while a field is not a score. */
  const typed = {
    lower: parseSignedIntegerInput(form.numbers["thresholds.lower"] ?? ""),
    upper: parseSignedIntegerInput(form.numbers["thresholds.upper"] ?? ""),
  };
  const gauge =
    typed.lower !== null && typed.upper !== null && typed.lower < typed.upper
      ? { lower: typed.lower, upper: typed.upper }
      : settings.thresholds;

  function submit(event: FormEvent) {
    event.preventDefault();
    const result = toBody(form, settings);
    if ("refused" in result) {
      setRefused(result.refused);
      return;
    }
    setRefused([]);
    setEdited([]);
    save.mutate({ body: result.body });
  }

  const shares = settings.weight_shares;
  const periodLabels = settings.period_rule_labels;
  const pending = save.isPending || reset.isPending;
  /** Form validation only: the live sum of the typed weights enables Save; the saved total is the API's. */
  const typedCents = typedWeightCents(form);
  const weightsEdited = MODELS.some((m) => edited.includes(`weights.${m}`));
  const weightsOff = typedCents !== null && weightsEdited && typedCents !== WEIGHTS_TOTAL_CENTS;
  const weightTotal =
    typedCents !== null && weightsEdited ? typedCents / 100 : toPlainNumber(settings.weight_total);

  return (
    <form onSubmit={submit} noValidate className="flex flex-col gap-6">
      <NothingSaved
        fields={fieldErrors}
        message={formMessage || problemMessages(reset.error).form}
      />

      <Fieldset
        legend="Target source"
        help="Which result drives target prices, the score and the plan's limit price."
      >
        <RadioGroup
          aria-label="Target source"
          className="grid-cols-2"
          value={form.consensus ? "consensus" : "default"}
          onValueChange={(value) => setForm((f) => ({ ...f, consensus: value === "consensus" }))}
        >
          <RadioCard
            value="consensus"
            title="Consensus"
            description="Weighted average of the models that give a value. A model with no value is left out and the rest re-weighted."
          />
          <RadioCard
            value="default"
            title="Default model"
            description="One model drives targets and score. Falls back to the consensus, with a notice, when it gives no value."
          />
        </RadioGroup>
        <div className="grid grid-cols-12 items-start gap-4">
          <div className="col-span-8">
            <Table title="Consensus weights">
              <TableHeader>
                <TableRow>
                  <TableHead>Model</TableHead>
                  <TableHead align="right" className="w-[130px]">
                    Weight
                  </TableHead>
                  <TableHead align="right" className="w-[110px]">
                    In the targets
                  </TableHead>
                  <TableHead align="right" className="w-[130px]">
                    In the score
                  </TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {MODELS.map((m) => {
                  const key = `weights.${m}`;
                  const error = errorOf(key);
                  return (
                    <TableRow key={m}>
                      <TableCell>
                        <span className="inline-flex items-center gap-2">
                          <Swatch model={m} />
                          {names[m]}
                        </span>
                      </TableCell>
                      <TableCell align="right" className="h-auto py-1.5 whitespace-normal">
                        <span className="inline-flex items-center gap-1.5">
                          <Input
                            aria-label={`Weight for ${names[m]}`}
                            aria-invalid={error ? true : undefined}
                            aria-describedby={error ? `${key}-error` : undefined}
                            inputMode="decimal"
                            numeric
                            className="h-[30px] w-20"
                            value={form.numbers[key] ?? ""}
                            onChange={(e) => setNumber(key, e.target.value)}
                          />
                          <span aria-hidden="true" className="text-muted-foreground">
                            %
                          </span>
                        </span>
                        {error && <FieldError id={`${key}-error`}>{error}</FieldError>}
                      </TableCell>
                      <TableCell align="right">{formatRatio(shares[m].targets)}</TableCell>
                      <TableCell
                        align="right"
                        className={m === "monte_carlo" ? "text-muted-foreground" : undefined}
                      >
                        {formatRatio(shares[m].score)}
                        {m === "monte_carlo" && <span className="text-xs"> (no score)</span>}
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
              <TableFooter>
                <TableRow>
                  <TableCell>Total</TableCell>
                  <TableCell align="right">{formatNumber(weightTotal)}%</TableCell>
                  <TableCell align="right">
                    {formatRatio(settings.weight_share_total.targets)}
                  </TableCell>
                  <TableCell align="right">
                    {formatRatio(settings.weight_share_total.score)}
                  </TableCell>
                </TableRow>
                {weightsEdited && (
                  <TableRow>
                    <TableCell colSpan={4} align="right" className="h-auto py-1.5">
                      <span className="text-xs text-muted-foreground">Applies when you save.</span>
                    </TableCell>
                  </TableRow>
                )}
                {weightsOff && (
                  <TableRow>
                    <TableCell colSpan={4} align="right" className="h-auto py-1.5">
                      <FieldError id="weights-total-error">Weights must total 100%</FieldError>
                    </TableCell>
                  </TableRow>
                )}
              </TableFooter>
            </Table>
          </div>
          <div className="col-span-4 flex flex-col gap-3">
            <Field label="Default model" hint="Used only when Default model is selected.">
              {(control) => (
                <Select
                  value={form.model}
                  disabled={form.consensus}
                  onValueChange={(value) => setForm((f) => ({ ...f, model: value as ModelId }))}
                >
                  <SelectTrigger {...control}>
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {MODELS.map((m) => (
                      <SelectItem key={m} value={m}>
                        {names[m]}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              )}
            </Field>
            <Alert tone="info">
              Weights set the share of each model in the consensus target prices. Monte Carlo gives
              targets but no score, so its share of the score is always 0 and the others are
              re-weighted.
            </Alert>
          </div>
        </div>
      </Fieldset>

      <Divider />

      <Fieldset
        legend="Label thresholds"
        help="The valuation score runs from −100 to +100. Scores between the two thresholds are On price."
      >
        <div className="grid grid-cols-12 items-end gap-4">
          <div className="col-span-3">{field("thresholds.upper", "Overpriced above")}</div>
          <div className="col-span-3">{field("thresholds.lower", "Underpriced below")}</div>
          <ThresholdsGauge thresholds={gauge} className="col-span-6" />
        </div>
      </Fieldset>

      <Divider />

      <Fieldset
        legend="Suggested analysis period"
        help="When you choose a sell window, this period is suggested. You can still override it on the Symbol screen."
      >
        <div className="max-w-[560px]">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Sell window</TableHead>
                <TableHead className="w-[200px]">Suggested period</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {[
                ...form.periods.map((period, i) => ({
                  label: periodLabels.steps[i] ?? "",
                  period,
                  set: (value: PeriodPreset) =>
                    setForm((f) => ({
                      ...f,
                      periods: f.periods.map((p, j) => (j === i ? value : p)),
                    })),
                })),
                {
                  label: periodLabels.longer,
                  period: form.longer,
                  set: (value: PeriodPreset) => setForm((f) => ({ ...f, longer: value })),
                },
              ].map((row) => (
                <TableRow key={row.label}>
                  <TableCell>{row.label}</TableCell>
                  <TableCell className="py-1">
                    <Select
                      value={row.period}
                      onValueChange={(value) => row.set(value as PeriodPreset)}
                    >
                      <SelectTrigger
                        aria-label={`Period for windows ${row.label.toLowerCase()}`}
                        className="h-[30px]"
                      >
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {PERIOD_PRESETS.map((p) => (
                          <SelectItem key={p.value} value={p.value}>
                            {p.label}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </Fieldset>

      <Divider />

      <Fieldset
        legend="Model parameters"
        help="Defaults suit most ETFs. Change them only if you know what they do."
      >
        <div className="grid grid-cols-2 gap-4">
          <ModelCard name={names.trend_channel} model="trend_channel">
            {field(
              "parameters.trend_channel_k",
              "Band width k",
              "Low / high = fair × e^(∓kσ).",
              "max-w-[200px]",
            )}
          </ModelCard>
          <ModelCard name={names.monte_carlo} model="monte_carlo">
            {field(
              "parameters.monte_carlo_paths",
              "Paths",
              "More paths: steadier results, slower.",
              "max-w-[200px]",
            )}
          </ModelCard>
          <ModelCard name={names.technical} model="technical" className="col-span-2">
            <div className="grid grid-cols-4 gap-4">
              {field("parameters.technical.bollinger_length", "Bollinger length (days)")}
              {field("parameters.technical.bollinger_width", "Bollinger width (σ)")}
              {field("parameters.technical.rsi_length", "RSI length (days)")}
              {field("parameters.technical.moving_average_length", "Moving average (days)")}
            </div>
          </ModelCard>
        </div>
        <p className="text-xs text-muted-foreground">{names.record_high} has no parameters.</p>
      </Fieldset>

      <Divider />

      <Fieldset
        legend="Minimum data points"
        help="Daily closes a model needs in the analysis period. With fewer, the Symbol screen shows a too-few-data warning."
      >
        <div className="grid grid-cols-4 gap-4">
          {MODELS.map((m) => (
            <div key={m}>{field(`min_points.${m}`, names[m])}</div>
          ))}
        </div>
      </Fieldset>

      <ActionRow>
        <Button type="submit" disabled={pending || weightsOff}>
          {save.isPending ? "Saving…" : "Save valuation settings"}
        </Button>
        <Button type="button" variant="ghost" disabled={pending} onClick={() => reset.mutate({})}>
          Reset to defaults
        </Button>
      </ActionRow>
    </form>
  );
}

function ModelCard({
  model,
  name,
  className,
  children,
}: {
  model: ModelId;
  name: string;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div className={`flex flex-col gap-3 rounded-lg border border-border p-4 ${className ?? ""}`}>
      <p className="inline-flex items-center gap-2 text-body-strong">
        <Swatch model={model} />
        {name}
      </p>
      {children}
    </div>
  );
}

/** Settings → Valuation (Settings-valuation): target source, weights, thresholds, period, models. */
export function ValuationSection() {
  const settings = useQuery(getValuationSettingsOptions());
  const [resets, setResets] = useState(0);
  return (
    <SectionCard
      id="valuation-settings"
      title="Valuation"
      description="How target prices, valuation scores and labels are computed. Changes apply everywhere, including the withdrawal plan."
      busy={settings.isPending}
    >
      {settings.isError ? (
        <SectionLoadError>Could not load the Valuation settings.</SectionLoadError>
      ) : !settings.data ? (
        <SectionLoading />
      ) : (
        <ValuationForm
          key={`${settings.data.settings_version}-${resets}`}
          settings={settings.data}
          onReset={() => setResets((n) => n + 1)}
        />
      )}
    </SectionCard>
  );
}
