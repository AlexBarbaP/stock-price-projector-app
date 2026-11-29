import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useId, useState, type FormEvent } from "react";
import {
  getWithdrawalSettingsOptions,
  getWithdrawalSettingsQueryKey,
  getWithdrawalYearOptions,
  getWithdrawalYearQueryKey,
  listWithdrawalYearsOptions,
  putWithdrawalSettingsMutation,
  putWithdrawalYearMutation,
  resetWithdrawalSettingsMutation,
} from "@/api/generated/@tanstack/react-query.gen";
import type {
  ScalingEffectBody,
  ValuationLabel,
  WithdrawalSettingsResponse,
  WithdrawalYearResponse,
} from "@/api/generated";
import { FormField } from "@/components/FormField";
import { LABEL_TEXT, ValuationLabelBadge } from "@/components/ValuationLabelBadge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Switch } from "@/components/ui/switch";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { invalidateOperations } from "@/features/wallet/ledgerViews";
import { parseDecimalInput } from "@/lib/decimal";
import { parseIntegerInput } from "@/lib/integer";
import { formatAmount, formatMultiplier, formatPercent } from "@/lib/format";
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

const AMOUNT_MESSAGE = "Enter an amount, like 24.000,00.";
const NEGATIVE_MESSAGE = "Enter € 0,00 or more.";
/** The plan is recalculated by the server after a save; these refetch it and its history. */
const PLAN_QUERIES = ["getWithdrawalPlan", "listWithdrawalPlanHistory"];
const LABELS: ValuationLabel[] = ["overpriced", "on_price", "underpriced"];

const amountText = (amount: string | null) => (amount === null ? "" : formatAmount(amount));

/** The Scaling effect in words; without the percentage while the typed multiplier is invalid. */
function effectText(label: ValuationLabel, effect: ScalingEffectBody, withPercent: boolean) {
  const percent = withPercent ? `${formatPercent(String(effect.percent), 0)} ` : "";
  switch (effect.kind) {
    case "more":
      return `Sell ${percent}more than the base amount`;
    case "less":
      return `Sell ${percent}less than the base amount`;
    case "base":
      return "Sell the base amount";
    case "never":
      return `Never sell ${LABEL_TEXT[label].toLowerCase()} ETFs`;
  }
}

function WithdrawalForm({
  year,
  years,
  onYear,
  data,
  settings,
}: {
  year: number;
  years: number[];
  onYear: (year: number) => void;
  data: WithdrawalYearResponse;
  settings: WithdrawalSettingsResponse;
}) {
  const queryClient = useQueryClient();
  const dividendsLabel = useId();
  const prefilled = data.target === null && data.previous_target !== null;
  const initialTarget = amountText(data.target ?? data.previous_target);
  const [target, setTarget] = useState(initialTarget);
  const [dividends, setDividends] = useState(data.dividends_count);
  /** The multipliers as saved: the Effect column and the fixed underpriced row follow them. */
  const [stored, setStored] = useState(settings);
  const shownMultipliers = (s: WithdrawalSettingsResponse) =>
    Object.fromEntries(LABELS.map((l) => [l, formatMultiplier(s.scaling[l])]));
  const [multipliers, setMultipliers] = useState<Record<string, string>>(() =>
    shownMultipliers(settings),
  );
  const [refused, setRefused] = useState<Record<string, string>>({});
  const [edited, setEdited] = useState<string[]>([]);
  /** Undrawn (W15): which of the two saves went through when the other was refused. */
  const [savedPart, setSavedPart] = useState<string>();
  const saveYear = useMutation(putWithdrawalYearMutation());
  const saveScaling = useMutation(putWithdrawalSettingsMutation());
  const reset = useMutation({
    ...resetWithdrawalSettingsMutation(),
    onSuccess: async (response) => {
      queryClient.setQueryData(getWithdrawalSettingsQueryKey(), response);
      setStored(response);
      setMultipliers(shownMultipliers(response));
      setRefused({});
      setSavedPart(undefined);
      await invalidateOperations(queryClient, PLAN_QUERIES);
      showSettingsSaved("Withdrawal");
    },
  });
  /** Underpriced is drawn fixed only while it is stored as 0 (spec 14, withdrawal). */
  const underpricedFixed = stored.effects.underpriced.kind === "never";

  const yearApi = problemMessages(saveYear.error, "path");
  const scalingApi = problemMessages(saveScaling.error, "path");
  const apiFields = Object.fromEntries(
    Object.entries({ ...yearApi.fields, ...scalingApi.fields }).filter(
      ([key]) => !edited.includes(key),
    ),
  );
  const errorOf = (key: string) => refused[key] ?? apiFields[key];
  const keys = ["target", ...LABELS.map((l) => `scaling.${l}`)];
  const fieldErrors = keys.filter((key) => errorOf(key) !== undefined).length;
  const stray = strayMessages(apiFields, new Set(keys), (key) =>
    key === "scaling" ? "Valuation scaling" : key.replace(/[._]/g, " "),
  );
  const message = [yearApi.form, scalingApi.form, ...stray].filter(Boolean).join(" ");
  const pending = saveYear.isPending || saveScaling.isPending || reset.isPending;

  const touch = (key: string) => {
    setEdited((all) => (all.includes(key) ? all : [...all, key]));
    setRefused((all) => Object.fromEntries(Object.entries(all).filter(([k]) => k !== key)));
  };

  async function submit(event: FormEvent) {
    event.preventDefault();
    const local: Record<string, string> = {};
    const amount = parseDecimalInput(target);
    if (amount === null) local.target = AMOUNT_MESSAGE;
    else if (amount.startsWith("-")) local.target = NEGATIVE_MESSAGE;
    const scaling: Record<string, string> = {};
    for (const l of LABELS) {
      const value = parseDecimalInput(multipliers[l] ?? "");
      if (value === null) local[`scaling.${l}`] = NUMBER_MESSAGE;
      else scaling[l] = value;
    }
    setRefused(local);
    setSavedPart(undefined);
    if (Object.keys(local).length > 0 || amount === null) return;
    setEdited([]);
    saveYear.reset();
    saveScaling.reset();

    const yearChanged = target !== initialTarget || dividends !== data.dividends_count || prefilled;
    const scalingChanged = LABELS.some((l) => multipliers[l] !== shownMultipliers(stored)[l]);
    const results = await Promise.allSettled([
      yearChanged
        ? saveYear
            .mutateAsync({ path: { year }, body: { target: amount, dividends_count: dividends } })
            .then((r) => queryClient.setQueryData(getWithdrawalYearQueryKey({ path: { year } }), r))
        : undefined,
      scalingChanged
        ? saveScaling
            .mutateAsync({
              body: {
                scaling: {
                  overpriced: scaling.overpriced ?? "0",
                  on_price: scaling.on_price ?? "0",
                  underpriced: underpricedFixed
                    ? stored.scaling.underpriced
                    : (scaling.underpriced ?? "0"),
                },
              },
            })
            .then((r) => {
              queryClient.setQueryData(getWithdrawalSettingsQueryKey(), r);
              setStored(r);
              setMultipliers(shownMultipliers(r));
            })
        : undefined,
    ]);
    if (results.some((r) => r.status === "fulfilled")) {
      await invalidateOperations(queryClient, PLAN_QUERIES);
    }
    const [yearResult, scalingResult] = results;
    if (yearChanged && scalingChanged && yearResult.status !== scalingResult.status) {
      setSavedPart(
        yearResult.status === "fulfilled"
          ? "The yearly target was saved; the valuation scaling was not."
          : "The valuation scaling was saved; the yearly target was not.",
      );
    }
    if (results.every((r) => r.status === "fulfilled")) showSettingsSaved("Withdrawal");
  }

  return (
    <form onSubmit={(e) => void submit(e)} noValidate className="flex flex-col gap-6">
      <NothingSaved fields={fieldErrors} message={message || undefined} saved={savedPart} />

      <Fieldset legend="Yearly target" className="gap-4">
        <div className="grid grid-cols-12 items-start gap-4">
          <div className="col-span-3 flex flex-col gap-1.5">
            <label htmlFor="withdrawal-year" className="text-[13px] leading-[18px] font-medium">
              Year
            </label>
            <Select
              value={String(year)}
              onValueChange={(value) => onYear(parseIntegerInput(value) ?? year)}
            >
              <SelectTrigger id="withdrawal-year">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {years.map((y) => (
                  <SelectItem key={y} value={String(y)}>
                    {y}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <div className="col-span-4">
            <FormField
              label="Yearly target"
              prefix="€"
              numeric
              inputMode="decimal"
              hint={
                prefilled
                  ? `Prefilled from last year's target; save to set the target for ${year}.`
                  : "A soft target: a shortfall is allowed and not carried over."
              }
              value={target}
              error={errorOf("target")}
              onChange={(e) => {
                touch("target");
                setTarget(e.target.value);
              }}
            />
          </div>
        </div>
        <div className="flex flex-col gap-1.5">
          <span id={dividendsLabel} className="text-[13px] leading-[18px] font-medium">
            Dividends count toward the target
          </span>
          <div className="flex items-center gap-2">
            <Switch
              aria-labelledby={dividendsLabel}
              aria-describedby={`${dividendsLabel}-help`}
              checked={dividends}
              onCheckedChange={setDividends}
            />
            <span className="text-small">{dividends ? "On" : "Off"}</span>
          </div>
          <p id={`${dividendsLabel}-help`} className="text-xs text-muted-foreground">
            Dividends received this year count as withdrawn, so the plan sells less.
          </p>
        </div>
      </Fieldset>

      <Divider />

      <Fieldset
        legend="Valuation scaling"
        help="The monthly amount is what is still to withdraw divided by the months left, multiplied by the factor for the portfolio's label. Sell more when prices are high, less when they are not."
      >
        <div className="max-w-[640px]">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Label</TableHead>
                <TableHead align="right" className="w-[200px]">
                  Multiplier
                </TableHead>
                <TableHead>Effect</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {LABELS.map((l) => {
                const key = `scaling.${l}`;
                const error = errorOf(key);
                const fixed = l === "underpriced" && underpricedFixed;
                const changed = multipliers[l] !== shownMultipliers(stored)[l];
                const effect = error
                  ? effectText(l, stored.effects[l], false)
                  : changed
                    ? "Applies when you save."
                    : `${effectText(l, stored.effects[l], true)}${fixed ? " (fixed)" : ""}`;
                return (
                  <TableRow key={l}>
                    <TableCell className="h-auto py-1.5 align-top">
                      <ValuationLabelBadge label={l} />
                    </TableCell>
                    <TableCell align="right" className="h-auto py-1.5 whitespace-normal">
                      <Input
                        aria-label={`Multiplier when ${LABEL_TEXT[l].toLowerCase()}`}
                        aria-invalid={error ? true : undefined}
                        aria-describedby={error ? `${key}-error` : undefined}
                        prefix="×"
                        numeric
                        inputMode="decimal"
                        disabled={fixed}
                        className="ml-auto h-[30px] w-[100px]"
                        value={multipliers[l] ?? ""}
                        onChange={(e) => {
                          touch(key);
                          setMultipliers((m) => ({ ...m, [l]: e.target.value }));
                        }}
                      />
                      {error && <FieldError id={`${key}-error`}>{error}</FieldError>}
                    </TableCell>
                    <TableCell className="h-auto py-1.5 align-top text-muted-foreground">
                      <span className="inline-block py-1">{effect}</span>
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </div>
      </Fieldset>

      <ActionRow>
        <Button type="submit" disabled={pending}>
          {saveYear.isPending || saveScaling.isPending ? "Saving…" : "Save withdrawal settings"}
        </Button>
        <Button type="button" variant="ghost" disabled={pending} onClick={() => reset.mutate({})}>
          Reset scaling to defaults
        </Button>
      </ActionRow>
    </form>
  );
}

function WithdrawalYearForm({ years, current }: { years: number[]; current: number }) {
  const [year, setYear] = useState(current);
  const yearQuery = useQuery(getWithdrawalYearOptions({ path: { year } }));
  const settings = useQuery(getWithdrawalSettingsOptions());
  if (yearQuery.isError || settings.isError)
    return <SectionLoadError>Could not load the Withdrawal settings.</SectionLoadError>;
  if (!yearQuery.data || !settings.data) return <SectionLoading />;
  return (
    <WithdrawalForm
      key={year}
      year={year}
      years={years}
      onYear={setYear}
      data={yearQuery.data}
      settings={settings.data}
    />
  );
}

/**
 * Settings → Withdrawal (Settings-withdrawal, Settings-error): one form for the yearly target of
 * a selectable year, the dividends switch and the Valuation scaling, with one save.
 */
export function WithdrawalSection() {
  const years = useQuery(listWithdrawalYearsOptions());
  return (
    <SectionCard
      id="withdrawal-settings"
      title="Withdrawal"
      description="What you want to withdraw this year and how the plan reacts to valuation. The plan recalculates when you save."
      busy={years.isPending}
    >
      {years.isError ? (
        <SectionLoadError>Could not load the Withdrawal settings.</SectionLoadError>
      ) : !years.data ? (
        <SectionLoading />
      ) : (
        <WithdrawalYearForm years={years.data.years} current={years.data.current} />
      )}
    </SectionCard>
  );
}
