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
import { problemMessages } from "@/lib/problem";
import { SettingsSaved } from "./SettingsSaved";

/** Presentation only: moves the decimal point two places, on the text, so no float rounding. */
function shift(value: string, places: number): string {
  const trimmed = value.trim();
  if (!/^\d*\.?\d*$/.test(trimmed) || trimmed === "" || trimmed === ".") return trimmed;
  const [whole = "", fraction = ""] = trimmed.split(".");
  let digits: string;
  let point: number;
  if (places > 0) {
    digits = whole + fraction.padEnd(places, "0");
    point = whole.length + places;
  } else {
    digits = whole.padStart(-places + 1, "0") + fraction;
    point = Math.max(whole.length, -places + 1) + places;
  }
  const intPart = digits.slice(0, point).replace(/^0+(?=\d)/, "") || "0";
  const fracPart = digits.slice(point).replace(/0+$/, "");
  return fracPart ? `${intPart}.${fracPart}` : intPart;
}
const toPercent = (fraction: string) => shift(fraction, 2);
const PERCENT_MESSAGE = "Enter a percentage such as 6.04";
/** Plain decimal only (decimal comma or point). Null means refuse; empty passes to the API. */
function toFraction(percent: string): string | null {
  const text = percent.trim().replace(",", ".");
  if (text === "") return "";
  if (!/^(\d+\.?\d*|\.\d+)$/.test(text)) return null;
  return shift(text, -2);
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

function fromRates(r: Box3RatesResponse): Values {
  return {
    year: String(r.year),
    deemedReturn: toPercent(r.deemed_return),
    allowance: r.allowance_per_person,
    rate: toPercent(r.rate),
    partner: r.fiscal_partner,
    allocation: r.fiscal_partner ? toPercent(r.owners_allocation) : "",
  };
}

function RatesRow({
  initial,
  isNew,
  onSaved,
}: {
  initial: Values;
  isNew: boolean;
  onSaved: () => void;
}) {
  const queryClient = useQueryClient();
  const [values, setValues] = useState(initial);
  const save = useMutation({
    ...putBox3RatesMutation(),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: listBox3RatesQueryKey() });
      await queryClient.invalidateQueries({
        predicate: ({ queryKey }) => {
          const head = queryKey[0];
          return (
            typeof head === "object" &&
            head !== null &&
            "_id" in head &&
            head._id === "getBox3Estimate"
          );
        },
      });
      onSaved();
    },
  });
  const [local, setLocal] = useState<Record<string, string>>({});
  const api = problemMessages(save.error);
  const label = values.year;
  const set = (patch: Partial<Values>) => setValues({ ...values, ...patch });

  function submit(event: FormEvent) {
    event.preventDefault();
    const deemed = toFraction(values.deemedReturn);
    const rate = toFraction(values.rate);
    const allocation = values.partner ? toFraction(values.allocation) : "";
    const refused: Record<string, string> = {};
    if (deemed === null) refused.deemed_return = PERCENT_MESSAGE;
    if (rate === null) refused.rate = PERCENT_MESSAGE;
    if (allocation === null) refused.owners_allocation = PERCENT_MESSAGE;
    setLocal(refused);
    if (deemed === null || rate === null || allocation === null) return;
    save.mutate({
      path: { year: Number(values.year) },
      body: {
        deemed_return: deemed,
        allowance_per_person: values.allowance.trim(),
        rate,
        fiscal_partner: values.partner,
        ...(allocation !== "" ? { owners_allocation: allocation } : {}),
      },
    });
  }

  function cell(name: string, field: string, value: string, change: (v: string) => void) {
    const error = local[field] ?? api.fields[field];
    const errorId = `${field}-error-${label}`;
    return (
      <td className="p-2 align-top">
        <Input
          aria-label={`${name} ${label}`}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? errorId : undefined}
          inputMode="decimal"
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

  const rendered = new Set(["year", "deemed_return", "allowance_per_person", "rate"]);
  if (values.partner) rendered.add("owners_allocation");
  const hidden = Object.entries(api.fields)
    .filter(([field]) => !rendered.has(field))
    .map(([field, message]) => `${field}: ${message}`);
  const rowMessage = [api.form, ...hidden].filter(Boolean).join(" ");

  return (
    <tr aria-label={`Rates ${label}`} className="border-t">
      <td className="p-2 align-top">
        {isNew ? (
          <Input
            aria-label="Year"
            aria-invalid={api.fields.year ? true : undefined}
            aria-describedby={api.fields.year ? `year-error-${label}` : undefined}
            inputMode="numeric"
            value={values.year}
            onChange={(e) => set({ year: e.target.value })}
          />
        ) : (
          <span className="inline-block py-2 font-medium">{values.year}</span>
        )}
        {api.fields.year && (
          <p id={`year-error-${label}`} className="mt-1 text-xs text-destructive">
            {api.fields.year}
          </p>
        )}
      </td>
      {cell("Deemed return %", "deemed_return", values.deemedReturn, (v) =>
        set({ deemedReturn: v }),
      )}
      {cell("Allowance per person €", "allowance_per_person", values.allowance, (v) =>
        set({ allowance: v }),
      )}
      {cell("Rate %", "rate", values.rate, (v) => set({ rate: v }))}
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
        cell("Your allocation %", "owners_allocation", values.allocation, (v) =>
          set({ allocation: v }),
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
                  <RatesRow key={r.year} initial={fromRates(r)} isNew={false} onSaved={done} />
                ))}
                {adding && <RatesRow initial={BLANK} isNew onSaved={done} />}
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
