import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import {
  getWithdrawalPlanOptions,
  getWithdrawalSettingsOptions,
  getWithdrawalSettingsQueryKey,
  getWithdrawalYearOptions,
  getWithdrawalYearQueryKey,
  putWithdrawalSettingsMutation,
  putWithdrawalYearMutation,
} from "@/api/generated/@tanstack/react-query.gen";
import type { WithdrawalSettingsBodyOutput, WithdrawalYearResponse } from "@/api/generated";
import { FormField } from "@/components/FormField";
import { Button } from "@/components/ui/button";
import { invalidateOperations } from "@/features/wallet/ledgerViews";
import { parseDecimalInput } from "@/lib/decimal";
import { problemMessages, strayMessages } from "@/lib/problem";
import { SettingsSaved } from "./SettingsSaved";

const AMOUNT_MESSAGE = "Enter an amount such as 12000,00";
const NUMBER_MESSAGE = "Enter a number such as 1,50";
/** The plan is recalculated by the server after a save; these refetch it and its history. */
const PLAN_QUERIES = ["getWithdrawalPlan", "listWithdrawalPlanHistory"];

const LABELS = [
  { key: "overpriced", name: "Overpriced" },
  { key: "on_price", name: "On price" },
  { key: "underpriced", name: "Underpriced" },
] as const;

const show = (value: string | number) => String(value).replace(".", ",");
function TargetForm({ year, data }: { year: number; data: WithdrawalYearResponse }) {
  const queryClient = useQueryClient();
  const prefilled = data.target === null && data.previous_target !== null;
  const [target, setTarget] = useState(show(data.target ?? data.previous_target ?? ""));
  const [dividends, setDividends] = useState(data.dividends_count);
  const [refused, setRefused] = useState(false);
  const [edited, setEdited] = useState(false);
  const [saved, setSaved] = useState(false);
  const save = useMutation({
    ...putWithdrawalYearMutation(),
    onSuccess: async (response) => {
      queryClient.setQueryData(getWithdrawalYearQueryKey({ path: { year } }), response);
      await invalidateOperations(queryClient, PLAN_QUERIES);
      setSaved(true);
    },
  });
  const api = problemMessages(save.error, "path");
  const fieldError = refused ? AMOUNT_MESSAGE : edited ? undefined : api.fields["target"];
  const stray = strayMessages(edited ? {} : api.fields, new Set(["target"]), (field) =>
    field.replace(/[._]/g, " "),
  );
  const message = [api.form, ...stray].filter(Boolean).join(" ");

  function submit(event: FormEvent) {
    event.preventDefault();
    setSaved(false);
    const amount = parseDecimalInput(target);
    if (amount === null) {
      setRefused(true);
      return;
    }
    setRefused(false);
    setEdited(false);
    save.mutate({ path: { year }, body: { target: amount, dividends_count: dividends } });
  }

  return (
    <form onSubmit={submit} className="mt-4 flex max-w-xl flex-col gap-4">
      <FormField
        label="Yearly target (€)"
        hint={
          prefilled
            ? `Prefilled from last year's target; save to set the target for ${year}.`
            : `The amount you want to withdraw in ${year}. A soft target.`
        }
        inputMode="decimal"
        value={target}
        error={fieldError}
        onChange={(e) => {
          setTarget(e.target.value);
          setRefused(false);
          setEdited(true);
        }}
      />
      <label className="flex items-center gap-2 text-sm">
        <input
          type="checkbox"
          checked={dividends}
          onChange={(e) => setDividends(e.target.checked)}
        />
        Dividends count toward the target
      </label>
      {message && (
        <p role="alert" className="text-sm text-destructive">
          {message}
        </p>
      )}
      <Button type="submit" className="self-start" disabled={save.isPending}>
        {save.isPending ? "Saving…" : "Save target"}
      </Button>
      <SettingsSaved open={saved} onClose={() => setSaved(false)} />
    </form>
  );
}

function MultipliersForm({ settings }: { settings: WithdrawalSettingsBodyOutput }) {
  const queryClient = useQueryClient();
  const [values, setValues] = useState<Record<string, string>>(() =>
    Object.fromEntries(LABELS.map((l) => [l.key, show(settings.scaling[l.key])])),
  );
  const [refused, setRefused] = useState<string[]>([]);
  const [edited, setEdited] = useState<string[]>([]);
  const [saved, setSaved] = useState(false);
  const save = useMutation({
    ...putWithdrawalSettingsMutation(),
    onSuccess: async (response) => {
      queryClient.setQueryData(getWithdrawalSettingsQueryKey(), response);
      await invalidateOperations(queryClient, PLAN_QUERIES);
      setSaved(true);
    },
  });
  const api = problemMessages(save.error, "path");
  const errorOf = (key: string) =>
    refused.includes(key)
      ? NUMBER_MESSAGE
      : edited.includes(key)
        ? undefined
        : api.fields[`scaling.${key}`];
  const shown = new Set(LABELS.map((l) => `scaling.${l.key}`));
  const stray = strayMessages(
    Object.fromEntries(
      Object.entries(api.fields).filter(([f]) => !edited.includes(f.replace("scaling.", ""))),
    ),
    shown,
    (field) => (field === "scaling" ? "Multipliers" : field.replace(/[._]/g, " ")),
  );
  const message = [api.form, ...stray].filter(Boolean).join(" ");

  function submit(event: FormEvent) {
    event.preventDefault();
    setSaved(false);
    const bad = LABELS.filter((l) => parseDecimalInput(values[l.key] ?? "") === null).map(
      (l) => l.key,
    );
    if (bad.length > 0) {
      setRefused(bad);
      return;
    }
    setRefused([]);
    setEdited([]);
    const get = (key: string) => parseDecimalInput(values[key] ?? "") ?? "0";
    save.mutate({
      body: {
        scaling: {
          overpriced: get("overpriced"),
          on_price: get("on_price"),
          underpriced: get("underpriced"),
        },
      },
    });
  }

  return (
    <form onSubmit={submit} className="mt-4 flex max-w-xl flex-col gap-4">
      <p className="text-sm text-muted-foreground">
        Each month&apos;s amount is multiplied by the factor for the portfolio label.
      </p>
      <div className="grid grid-cols-3 gap-3">
        {LABELS.map((l) => (
          <FormField
            key={l.key}
            label={`${l.name} multiplier`}
            inputMode="decimal"
            value={values[l.key] ?? ""}
            error={errorOf(l.key)}
            onChange={(e) => {
              setValues({ ...values, [l.key]: e.target.value });
              setRefused((keys) => keys.filter((k) => k !== l.key));
              setEdited((keys) => (keys.includes(l.key) ? keys : [...keys, l.key]));
            }}
          />
        ))}
      </div>
      {message && (
        <p role="alert" className="text-sm text-destructive">
          {message}
        </p>
      )}
      <Button type="submit" className="self-start" disabled={save.isPending}>
        {save.isPending ? "Saving…" : "Save multipliers"}
      </Button>
      <SettingsSaved open={saved} onClose={() => setSaved(false)} />
    </form>
  );
}

function WithdrawalForms({ year }: { year: number }) {
  const yearQuery = useQuery(getWithdrawalYearOptions({ path: { year } }));
  const settings = useQuery(getWithdrawalSettingsOptions());
  if (yearQuery.isError || settings.isError) return <LoadError />;
  if (!yearQuery.data || !settings.data) return <Loading />;
  return (
    <>
      <TargetForm year={year} data={yearQuery.data} />
      <h4 className="mt-8 text-sm font-medium">Multipliers by portfolio label</h4>
      <MultipliersForm settings={settings.data} />
    </>
  );
}

const LoadError = () => (
  <p role="alert" className="mt-4 text-sm text-destructive">
    Could not load the Withdrawal settings.
  </p>
);
const Loading = () => <p className="mt-4 text-sm text-muted-foreground">Loading…</p>;

/**
 * Settings → Withdrawal: yearly target for the current year, dividends toggle, scaling multipliers.
 * The year is the plan's (the server's clock). No endpoint gives the year without a recalculation,
 * so when the plan cannot be read the browser's year stands in: the forms never lock out.
 */
export function WithdrawalSection() {
  const plan = useQuery(getWithdrawalPlanOptions());
  const fallback = plan.isError && !plan.data;
  const year = plan.data?.year ?? (fallback ? new Date().getFullYear() : undefined);
  return (
    <section aria-labelledby="withdrawal-settings">
      <h3 id="withdrawal-settings" className="text-base font-medium">
        Withdrawal
      </h3>
      {fallback && year !== undefined && (
        <p className="mt-2 text-sm text-muted-foreground">
          Could not load the plan; showing {year}.
        </p>
      )}
      {year === undefined ? <Loading /> : <WithdrawalForms year={year} />}
    </section>
  );
}
