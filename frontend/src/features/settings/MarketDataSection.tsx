import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import {
  getMarketDataSettingsOptions,
  getMarketDataSettingsQueryKey,
  updateMarketDataSettingsMutation,
} from "@/api/generated/@tanstack/react-query.gen";
import { FormField } from "@/components/FormField";
import { Button } from "@/components/ui/button";
import { problemMessages } from "@/lib/problem";
import { SettingsSaved } from "./SettingsSaved";
import { parseIntegerInput } from "@/lib/integer";

type Values = { interval: string; jobTime: string };

function MarketDataForm({ initial }: { initial: Values }) {
  const queryClient = useQueryClient();
  const [values, setValues] = useState(initial);
  const [saved, setSaved] = useState(false);
  const save = useMutation({
    ...updateMarketDataSettingsMutation(),
    onSuccess: (data) => {
      queryClient.setQueryData(getMarketDataSettingsQueryKey(), data);
      setSaved(true);
    },
  });
  const [required, setRequired] = useState<string | null>(null);
  const api = problemMessages(save.error);

  function submit(event: FormEvent) {
    event.preventDefault();
    setSaved(false);
    if (values.interval.trim() === "") {
      setRequired("The minimum interval is required.");
      return;
    }
    const interval = parseIntegerInput(values.interval);
    if (interval === null) {
      setRequired("The minimum interval must be a whole number of minutes.");
      return;
    }
    setRequired(null);
    save.mutate({ body: { min_quote_interval_minutes: interval, job_time: values.jobTime } });
  }

  return (
    <form className="mt-4 flex flex-col gap-4" onSubmit={submit} noValidate>
      <FormField
        label="Minimum quote refresh interval (minutes)"
        type="number"
        inputMode="numeric"
        hint="A quote is not fetched again before this many minutes have passed."
        value={values.interval}
        onChange={(e) => setValues({ ...values, interval: e.target.value })}
        error={required ?? api.fields.min_quote_interval_minutes}
      />
      <FormField
        label="Daily job time (Europe/Amsterdam)"
        type="time"
        hint="When the daily price job runs."
        value={values.jobTime}
        onChange={(e) => setValues({ ...values, jobTime: e.target.value })}
        error={api.fields.job_time}
      />
      {api.form && (
        <p role="alert" className="text-sm text-destructive">
          {api.form}
        </p>
      )}
      <Button type="submit" className="self-start" disabled={save.isPending}>
        {save.isPending ? "Saving…" : "Save"}
      </Button>
      <SettingsSaved open={saved} onClose={() => setSaved(false)} />
    </form>
  );
}

/** Settings → Market data: how often quotes refresh and when the daily price job runs. */
export function MarketDataSection() {
  const settings = useQuery(getMarketDataSettingsOptions());
  return (
    <section aria-labelledby="market-data-settings" className="max-w-md">
      <h3 id="market-data-settings" className="text-base font-medium">
        Market data
      </h3>
      {settings.data ? (
        <MarketDataForm
          initial={{
            interval: String(settings.data.min_quote_interval_minutes),
            jobTime: settings.data.job_time,
          }}
        />
      ) : settings.isError ? (
        <p role="alert" className="mt-4 text-sm text-destructive">
          Could not load the market data settings.
        </p>
      ) : (
        <p className="mt-4 text-sm text-muted-foreground">Loading…</p>
      )}
    </section>
  );
}
