import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import {
  getMarketDataSettingsOptions,
  getMarketDataSettingsQueryKey,
  updateMarketDataSettingsMutation,
} from "@/api/generated/@tanstack/react-query.gen";
import { FormField } from "@/components/FormField";
import { Button } from "@/components/ui/button";
import { parseIntegerInput } from "@/lib/integer";
import { problemMessages, strayMessages } from "@/lib/problem";
import {
  ActionRow,
  NothingSaved,
  SectionCard,
  SectionLoadError,
  SectionLoading,
  showSettingsSaved,
} from "./SettingsLayout";

const TIME = /^([01]\d|2[0-3]):[0-5]\d$/;

type Values = { interval: string; jobTime: string };

function MarketDataForm({ initial }: { initial: Values }) {
  const queryClient = useQueryClient();
  const [values, setValues] = useState(initial);
  const [refused, setRefused] = useState<Record<string, string>>({});
  const save = useMutation({
    ...updateMarketDataSettingsMutation(),
    onSuccess: (data) => {
      queryClient.setQueryData(getMarketDataSettingsQueryKey(), data);
      showSettingsSaved("Market data");
    },
  });
  const api = problemMessages(save.error);
  const errorOf = (key: string) => refused[key] ?? api.fields[key];
  const keys = ["min_quote_interval_minutes", "job_time"];
  const fields = keys.filter((key) => errorOf(key) !== undefined).length;
  const stray = strayMessages(api.fields, new Set(keys), (key) => key.replace(/_/g, " "));
  const message = [api.form, ...stray].filter(Boolean).join(" ");

  const edit = (key: string, patch: Partial<Values>) => {
    setValues((v) => ({ ...v, ...patch }));
    setRefused((all) => Object.fromEntries(Object.entries(all).filter(([k]) => k !== key)));
  };

  function submit(event: FormEvent) {
    event.preventDefault();
    const local: Record<string, string> = {};
    const interval = parseIntegerInput(values.interval);
    if (values.interval.trim() === "") local.min_quote_interval_minutes = "Enter the minutes.";
    else if (interval === null)
      local.min_quote_interval_minutes = "Enter a whole number of minutes, like 15.";
    if (!TIME.test(values.jobTime.trim())) local.job_time = "Enter a time, like 22:00.";
    setRefused(local);
    if (Object.keys(local).length > 0 || interval === null) return;
    save.mutate({
      body: { min_quote_interval_minutes: interval, job_time: values.jobTime.trim() },
    });
  }

  return (
    <form className="flex flex-col gap-5" onSubmit={submit} noValidate>
      <NothingSaved fields={fields} message={message || undefined} />
      <div className="grid grid-cols-12 items-start gap-4">
        <div className="col-span-4">
          <FormField
            label="Minimum quote refresh interval"
            suffix="minutes"
            numeric
            inputMode="numeric"
            hint="A delayed quote is refreshed when you open a symbol, at most this often. Keeps within the provider's limits."
            value={values.interval}
            onChange={(e) => edit("min_quote_interval_minutes", { interval: e.target.value })}
            error={errorOf("min_quote_interval_minutes")}
          />
        </div>
        <div className="col-span-4">
          <FormField
            label="Daily price update"
            numeric
            inputMode="numeric"
            hint="Time the daily closing prices are fetched."
            value={values.jobTime}
            onChange={(e) => edit("job_time", { jobTime: e.target.value })}
            error={errorOf("job_time")}
          />
        </div>
      </div>
      <ActionRow>
        <Button type="submit" disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save market data settings"}
        </Button>
      </ActionRow>
    </form>
  );
}

/** Settings → Market data (Settings-saved): how often quotes refresh and when daily prices are fetched. */
export function MarketDataSection() {
  const settings = useQuery(getMarketDataSettingsOptions());
  return (
    <SectionCard
      id="market-data-settings"
      title="Market data"
      description="How often prices are fetched from the data provider."
      busy={settings.isPending}
    >
      {settings.data ? (
        <MarketDataForm
          initial={{
            interval: String(settings.data.min_quote_interval_minutes),
            jobTime: settings.data.job_time,
          }}
        />
      ) : settings.isError ? (
        <SectionLoadError>Could not load the market data settings.</SectionLoadError>
      ) : (
        <SectionLoading />
      )}
    </SectionCard>
  );
}
