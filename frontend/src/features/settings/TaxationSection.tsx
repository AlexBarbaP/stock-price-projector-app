import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import {
  listBox3RatesOptions,
  listBox3RatesQueryKey,
  putBox3RatesMutation,
} from "@/api/generated/@tanstack/react-query.gen";
import type { Box3RatesResponse } from "@/api/generated";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { shift, toPercent } from "@/lib/format";
import { invalidateOperations } from "@/features/wallet/ledgerViews";
import { parseDecimalInput } from "@/lib/decimal";
import { problemMessages, strayMessages } from "@/lib/problem";
import { SettingsSaved } from "./SettingsSaved";
import { parseIntegerInput } from "@/lib/integer";

const AMOUNT_MESSAGE = "Enter an amount such as 1.234,50";
const PERCENT_MESSAGE = "Enter a percentage such as 5,5";
/** Plain decimal only (decimal comma or point). Null means refuse; empty passes to the API. */
function toFraction(percent: string): string | null {
  if (percent.trim() === "") return "";
  const text = parseDecimalInput(percent);
  return text === null ? null : shift(text, -2);
}

type Values = {
  year: string;
  deemedReturn: string;
  allowance: string;
  rate: string;
  partner: boolean;
  allocation: string;
};

const BLANK: Values = {
  year: "",
  deemedReturn: "",
  allowance: "",
  rate: "",
  partner: false,
  allocation: "",
};

const comma = (decimal: string) => decimal.replace(".", ",");

const FIELD_LABELS: Record<string, string> = {
  year: "Year",
  deemed_return: "Deemed return %",
  allowance_per_person: "Allowance per person €",
  rate: "Rate %",
  owners_allocation: "Your allocation %",
};

function fromRates(r: Box3RatesResponse): Values {
  return {
    year: String(r.year),
    deemedReturn: comma(toPercent(r.deemed_return)),
    allowance: comma(r.allowance_per_person),
    rate: comma(toPercent(r.rate)),
    partner: r.fiscal_partner,
    allocation: r.fiscal_partner ? comma(toPercent(r.owners_allocation)) : "",
  };
}

function RatesRow({
  initial,
  isNew,
  existingYears,
  onSaved,
}: {
  initial: Values;
  isNew: boolean;
  existingYears: number[];
  onSaved: () => void;
}) {
  const queryClient = useQueryClient();
  const [values, setValues] = useState(initial);
  const save = useMutation({
    ...putBox3RatesMutation(),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: listBox3RatesQueryKey() });
      await invalidateOperations(queryClient, ["getBox3Estimate"]);
      onSaved();
    },
  });
  const [local, setLocal] = useState<Record<string, string>>({});
  const api = problemMessages(save.error);
  const label = values.year;
  const idSuffix = isNew ? "new" : label;
  const set = (patch: Partial<Values>, field?: string) => {
    setValues({ ...values, ...patch });
    if (field)
      setLocal((current) =>
        Object.fromEntries(Object.entries(current).filter(([k]) => k !== field)),
      );
  };

  function submit(event: FormEvent) {
    event.preventDefault();
    const deemed = toFraction(values.deemedReturn);
    const rate = toFraction(values.rate);
    const allocation = values.partner ? toFraction(values.allocation) : "";
    const refused: Record<string, string> = {};
    const year = parseIntegerInput(values.year);
    if (year === null) {
      refused.year = "Enter the year as a whole number.";
    } else if (isNew && existingYears.includes(year)) {
      refused.year = `Rates for ${values.year} already exist. Edit that row instead.`;
    }
    const allowance = parseDecimalInput(values.allowance);
    if (allowance === null) refused.allowance_per_person = AMOUNT_MESSAGE;
    if (deemed === null) refused.deemed_return = PERCENT_MESSAGE;
    if (rate === null) refused.rate = PERCENT_MESSAGE;
    if (allocation === null) refused.owners_allocation = PERCENT_MESSAGE;
    setLocal(refused);
    if (
      Object.keys(refused).length > 0 ||
      deemed === null ||
      rate === null ||
      allocation === null ||
      allowance === null ||
      year === null
    )
      return;
    save.mutate({
      path: { year },
      body: {
        deemed_return: deemed,
        allowance_per_person: allowance,
        rate,
        fiscal_partner: values.partner,
        ...(allocation !== "" ? { owners_allocation: allocation } : {}),
      },
    });
  }

  function cell(
    name: string,
    field: string,
    value: string,
    change: (v: string) => void,
    placeholder?: string,
  ) {
    const error = local[field] ?? api.fields[field];
    const errorId = `${field}-error-${idSuffix}`;
    return (
      <td className="p-2 align-top">
        <Input
          aria-label={`${name} ${label}`}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? errorId : undefined}
          inputMode="decimal"
          placeholder={placeholder}
          value={value}
          onChange={(e) => change(e.target.value)}
        />
        {error && (
          <p id={errorId} className="mt-1 text-xs text-destructive">
            {error}
          </p>
        )}
      </td>
    );
  }

  const yearError = local.year ?? api.fields.year;
  const rendered = new Set(["year", "deemed_return", "allowance_per_person", "rate"]);
  if (values.partner) rendered.add("owners_allocation");
  const hidden = strayMessages(api.fields, rendered, (field) => FIELD_LABELS[field] ?? field);
  const rowMessage = [api.form, ...hidden].filter(Boolean).join(" ");

  return (
    <tr aria-label={`Rates ${label}`} className="border-t">
      <td className="p-2 align-top">
        {isNew ? (
          <Input
            aria-label="Year"
            aria-invalid={yearError ? true : undefined}
            aria-describedby={yearError ? `year-error-${idSuffix}` : undefined}
            inputMode="numeric"
            value={values.year}
            onChange={(e) => set({ year: e.target.value }, "year")}
          />
        ) : (
          <span className="inline-block py-2 font-medium">{values.year}</span>
        )}
        {yearError && (
          <p id={`year-error-${idSuffix}`} className="mt-1 text-xs text-destructive">
            {yearError}
          </p>
        )}
      </td>
      {cell("Deemed return %", "deemed_return", values.deemedReturn, (v) =>
        set({ deemedReturn: v }, "deemed_return"),
      )}
      {cell("Allowance per person €", "allowance_per_person", values.allowance, (v) =>
        set({ allowance: v }, "allowance_per_person"),
      )}
      {cell("Rate %", "rate", values.rate, (v) => set({ rate: v }, "rate"))}
      <td className="p-2 align-top">
        <input
          type="checkbox"
          className="mt-2.5"
          aria-label={`Fiscal partner ${label}`}
          checked={values.partner}
          onChange={(e) => set({ partner: e.target.checked })}
        />
      </td>
      {values.partner ? (
        cell(
          "Your allocation %",
          "owners_allocation",
          values.allocation,
          (v) => set({ allocation: v }, "owners_allocation"),
          "50",
        )
      ) : (
        <td className="p-2 text-muted-foreground">–</td>
      )}
      <td className="p-2 align-top">
        <form onSubmit={submit}>
          <Button type="submit" aria-label={`Save ${label}`} disabled={save.isPending}>
            {save.isPending ? "Saving…" : "Save"}
          </Button>
        </form>
        {rowMessage && (
          <p role="alert" className="mt-1 text-xs text-destructive">
            {rowMessage}
          </p>
        )}
      </td>
    </tr>
  );
}

/** Settings → Taxation: Box 3 rates per year, from the Belastingdienst's published figures. */
export function TaxationSection() {
  const rates = useQuery(listBox3RatesOptions());
  const [adding, setAdding] = useState(false);
  const [saved, setSaved] = useState(false);
  const items = rates.data?.items ?? [];
  const years = items.map((r) => r.year);

  function done() {
    setAdding(false);
    setSaved(true);
  }

  return (
    <section aria-labelledby="taxation-settings">
      <h3 id="taxation-settings" className="text-base font-medium">
        Taxation (Box 3)
      </h3>
      {rates.isError ? (
        <p role="alert" className="mt-4 text-sm text-destructive">
          Could not load the Box 3 rates.
        </p>
      ) : !rates.data ? (
        <p className="mt-4 text-sm text-muted-foreground">Loading…</p>
      ) : (
        <div className="mt-4 flex flex-col gap-4">
          {items.length === 0 && !adding && (
            <p className="text-sm text-muted-foreground">
              No rates yet. Enter rates per year from the Belastingdienst's published figures.
            </p>
          )}
          {(items.length > 0 || adding) && (
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-muted-foreground">
                  <th className="p-2 font-medium">Year</th>
                  <th className="p-2 font-medium">Deemed return %</th>
                  <th className="p-2 font-medium">Allowance per person €</th>
                  <th className="p-2 font-medium">Rate %</th>
                  <th className="p-2 font-medium">Fiscal partner</th>
                  <th className="p-2 font-medium">Your allocation %</th>
                  <th className="p-2" />
                </tr>
              </thead>
              <tbody>
                {items.map((r) => (
                  <RatesRow
                    key={r.year}
                    initial={fromRates(r)}
                    isNew={false}
                    existingYears={years}
                    onSaved={done}
                  />
                ))}
                {adding && <RatesRow initial={BLANK} isNew existingYears={years} onSaved={done} />}
              </tbody>
            </table>
          )}
          {!adding && (
            <Button variant="outline" className="self-start" onClick={() => setAdding(true)}>
              Add year
            </Button>
          )}
        </div>
      )}
      <SettingsSaved open={saved} onClose={() => setSaved(false)} />
    </section>
  );
}
