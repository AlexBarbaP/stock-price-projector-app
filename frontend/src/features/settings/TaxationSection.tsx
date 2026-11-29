import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { AlertTriangle, Pencil, Plus, Trash2 } from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";
import {
  deleteBox3RatesMutation,
  listBox3RatesOptions,
  listBox3RatesQueryKey,
  putBox3RatesMutation,
} from "@/api/generated/@tanstack/react-query.gen";
import type { Box3RatesBody, Box3RatesListResponse, Box3RatesResponse } from "@/api/generated";
import { ConfirmDialog } from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { showToast } from "@/components/ui/sonner";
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
import { formatAmount, formatRate, shift } from "@/lib/format";
import { parseIntegerInput } from "@/lib/integer";
import { problemMessages, strayMessages } from "@/lib/problem";
import {
  ActionRow,
  FieldError,
  NothingSaved,
  SectionCard,
  SectionLoadError,
  SectionLoading,
  showSettingsSaved,
} from "./SettingsLayout";

const AMOUNT_MESSAGE = "Enter an amount, like 57.684,00.";
const PERCENT_MESSAGE = "Enter a percentage, like 36,00.";
const YEAR_MESSAGE = "Enter the year as a whole number.";

/** Plain decimal only (decimal comma or point). Null means refuse; empty passes to the API. */
function toFraction(percent: string): string | null {
  if (percent.trim() === "") return "";
  const text = parseDecimalInput(percent);
  return text === null ? null : shift(text, -2);
}

/** A fraction as the percentage typed into a "%" field: "0.36" is "36,00" (two decimals at least). */
const percentText = (fraction: string) => formatRate(fraction).slice(0, -1);

type Values = {
  year: string;
  deemedReturn: string;
  allowance: string;
  rate: string;
  partner: boolean;
  allocation: string;
};

/** A row being edited: a stored year, a year that had no rates, or a year added by the owner. */
type Row = { key: string; kind: "stored" | "missing" | "added"; year: number; values: Values };

const blank = (year: string): Values => ({
  year,
  deemedReturn: "",
  allowance: "",
  rate: "",
  partner: false,
  allocation: "",
});

function fromRates(r: Box3RatesResponse): Values {
  return {
    year: String(r.year),
    deemedReturn: percentText(r.deemed_return),
    allowance: formatAmount(r.allowance_per_person),
    rate: percentText(r.rate),
    partner: r.fiscal_partner,
    allocation: r.fiscal_partner ? percentText(r.owners_allocation) : "",
  };
}

/** "2025 was saved." or "2025 and 2024 were saved."; nothing when no year was saved. */
function savedPart(years: number[]): string | undefined {
  if (years.length === 0) return undefined;
  const names = years.map(String);
  const last = names.pop();
  return names.length === 0 ? `${last} was saved.` : `${names.join(", ")} and ${last} were saved.`;
}

const FIELD_LABELS: Record<string, string> = {
  year: "Year",
  deemed_return: "Deemed return",
  allowance_per_person: "Tax-free allowance",
  rate: "Rate",
  owners_allocation: "Your allocation",
};

type RowErrors = { fields: Record<string, string>; form?: string };
type Body = { path: { year: number }; body: Box3RatesBody };

/** The PUT of one row, or the fields it refuses. */
function toRequest(
  values: Values,
  isNew: boolean,
  stored: number[],
): { year: number; request: Body } | { refused: Record<string, string> } {
  const refused: Record<string, string> = {};
  const year = parseIntegerInput(values.year);
  if (year === null) refused.year = YEAR_MESSAGE;
  else if (isNew && stored.includes(year))
    refused.year = `Rates for ${values.year} already exist. Edit that row instead.`;
  const allowance = parseDecimalInput(values.allowance);
  if (allowance === null) refused.allowance_per_person = AMOUNT_MESSAGE;
  const deemed = toFraction(values.deemedReturn);
  if (deemed === null) refused.deemed_return = PERCENT_MESSAGE;
  const rate = toFraction(values.rate);
  if (rate === null) refused.rate = PERCENT_MESSAGE;
  const allocation = values.partner ? toFraction(values.allocation) : "";
  if (allocation === null) refused.owners_allocation = PERCENT_MESSAGE;
  if (
    year === null ||
    allowance === null ||
    deemed === null ||
    rate === null ||
    allocation === null
  )
    return { refused };
  return {
    year,
    request: {
      path: { year },
      body: {
        deemed_return: deemed,
        allowance_per_person: allowance,
        rate,
        fiscal_partner: values.partner,
        ...(allocation !== "" ? { owners_allocation: allocation } : {}),
      },
    },
  };
}

function initialRows(list: Box3RatesListResponse): Row[] {
  const rows: Row[] = [
    ...list.items.map((r) => ({
      key: String(r.year),
      kind: "stored" as const,
      year: r.year,
      values: fromRates(r),
    })),
    ...list.years_without_rates.map((year) => ({
      key: String(year),
      kind: "missing" as const,
      year,
      values: blank(String(year)),
    })),
  ];
  return rows.sort((a, b) => b.year - a.year);
}

const sameValues = (a?: Values, b?: Values) => JSON.stringify(a) === JSON.stringify(b);

/**
 * The rows after the list was read again: the server's copy, except where the owner has edits
 * that were not just saved or deleted (a refused row, another row's unsaved edits).
 */
function mergeRows(fresh: Row[], current: Row[], before: Row[], settled: string[]): Row[] {
  return fresh.map((row) => {
    if (settled.includes(row.key)) return row;
    const edited = current.find((r) => r.key === row.key);
    const was = before.find((r) => r.key === row.key);
    return edited && !sameValues(edited.values, was?.values)
      ? { ...row, values: edited.values }
      : row;
  });
}

function RatesEditor({
  list,
  readAt,
  addedKeys,
  onAddedSaved,
}: {
  list: Box3RatesListResponse;
  /** When the list was last read; a new read merges into the rows. */
  readAt: number;
  /** The years the owner added with "Add year" and has not saved yet, newest first. */
  addedKeys: string[];
  onAddedSaved: (keys: string[]) => void;
}) {
  const queryClient = useQueryClient();
  const [listed, setListed] = useState(() => initialRows(list));
  /** The list the rows were last merged from, and the rows a save or delete just settled. */
  const [seen, setSeen] = useState(list);
  const [seenAt, setSeenAt] = useState(readAt);
  const [settled, setSettled] = useState<string[]>([]);
  if (seenAt !== readAt) {
    // Read again after a save or delete: merge instead of remounting, so a refused row keeps the
    // owner's typed values and its error, and unsaved edits in other rows survive.
    setListed(mergeRows(initialRows(list), listed, initialRows(seen), settled));
    setSeen(list);
    setSeenAt(readAt);
    setSettled([]);
  }
  const [addedValues, setAddedValues] = useState<Record<string, Values>>({});
  const added: Row[] = addedKeys.map((key) => ({
    key,
    kind: "added",
    year: 0,
    values: addedValues[key] ?? blank(""),
  }));
  const rows = [...added, ...listed];
  /** Missing years the owner opened for editing. */
  const [opened, setOpened] = useState<string[]>([]);
  const [errors, setErrors] = useState<Record<string, RowErrors>>({});
  const [deleting, setDeleting] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  /** The years a partly failed save did store, named in the alert. */
  const [savedYears, setSavedYears] = useState<number[]>([]);
  const put = useMutation(putBox3RatesMutation());
  const remove = useMutation({
    ...deleteBox3RatesMutation(),
    onSuccess: async (_data, variables) => {
      const key = String(variables.path.year);
      setDeleting(null);
      setSettled((keys) => [...keys, key]);
      setErrors((all) => Object.fromEntries(Object.entries(all).filter(([k]) => k !== key)));
      await refresh();
      showToast({
        tone: "success",
        title: "Box 3 rates deleted",
        description: `${variables.path.year} has no rates now.`,
      });
    },
  });
  const initial = initialRows(seen);
  const storedYears = list.items.map((r) => r.year);

  async function refresh() {
    await queryClient.invalidateQueries({ queryKey: listBox3RatesQueryKey() });
    await invalidateOperations(queryClient, ["getBox3Estimate"]);
  }

  const editing = (row: Row) => row.kind !== "missing" || opened.includes(row.key);
  const dirty = (row: Row) =>
    row.kind !== "stored" ||
    !sameValues(row.values, initial.find((r) => r.key === row.key)?.values);

  const setValues = (key: string, patch: Partial<Values>, field?: string) => {
    if (key.startsWith("added-")) {
      setAddedValues((all) => ({ ...all, [key]: { ...(all[key] ?? blank("")), ...patch } }));
    } else {
      setListed((all) =>
        all.map((r) => (r.key === key ? { ...r, values: { ...r.values, ...patch } } : r)),
      );
    }
    if (field)
      setErrors((all) => {
        const row = all[key];
        if (!row) return all;
        const fields = Object.fromEntries(Object.entries(row.fields).filter(([f]) => f !== field));
        return { ...all, [key]: { ...row, fields } };
      });
  };

  async function submit(event: FormEvent) {
    event.preventDefault();
    const toSave = rows.filter((r) => editing(r) && dirty(r));
    const next: Record<string, RowErrors> = {};
    const requests: { key: string; request: Body }[] = [];
    for (const row of toSave) {
      const result = toRequest(row.values, row.kind !== "stored", storedYears);
      if ("refused" in result) next[row.key] = { fields: result.refused };
      else requests.push({ key: row.key, request: result.request });
    }
    setErrors(next);
    if (Object.keys(next).length > 0) {
      // Refused before any request: what an earlier save wrote is not this save's news.
      setSavedYears([]);
      return;
    }
    setSaving(true);
    const failed: Record<string, RowErrors> = {};
    const done: { key: string; year: number }[] = [];
    for (const { key, request } of requests) {
      try {
        await put.mutateAsync(request);
        done.push({ key, year: request.path.year });
      } catch (error) {
        failed[key] = problemMessages(error as Parameters<typeof problemMessages>[0]);
      }
    }
    setSaving(false);
    setErrors(failed);
    setSavedYears(Object.keys(failed).length > 0 ? done.map((d) => d.year) : []);
    if (done.length === 0) return;
    const doneKeys = done.map((d) => d.key);
    onAddedSaved(doneKeys.filter((k) => k.startsWith("added-")));
    setSettled((keys) => [...keys, ...doneKeys, ...done.map((d) => String(d.year))]);
    if (Object.keys(failed).length === 0) showSettingsSaved("Box 3");
    await refresh();
  }

  const fieldErrors = Object.values(errors).reduce(
    (count, row) => count + Object.keys(row.fields).length,
    0,
  );
  const rowMessages = Object.entries(errors).flatMap(([key, row]) => {
    const values = rows.find((r) => r.key === key)?.values;
    const rendered = new Set(["year", "deemed_return", "allowance_per_person", "rate"]);
    if (values?.partner) rendered.add("owners_allocation");
    const stray = strayMessages(row.fields, rendered, (f) => FIELD_LABELS[f] ?? f);
    return [row.form, ...stray].filter(Boolean).map((m) => `${values?.year ?? key}: ${m}`);
  });

  return (
    <>
      <form
        id="box3-rates"
        onSubmit={(e) => void submit(e)}
        noValidate
        className="flex flex-col gap-5"
      >
        <NothingSaved
          fields={rowMessages.length > 0 ? 0 : fieldErrors}
          message={rowMessages.join(" ") || undefined}
          saved={savedPart(savedYears)}
        />
        <Table aria-label="Box 3 rates per year">
          <TableHeader>
            <TableRow>
              <TableHead className="w-[100px]">Year</TableHead>
              <TableHead align="right">Deemed return</TableHead>
              <TableHead align="right">Tax-free allowance</TableHead>
              <TableHead align="right">Rate</TableHead>
              <TableHead>Fiscal partner</TableHead>
              <TableHead align="right">Your allocation</TableHead>
              <TableHead className="w-12">
                <span className="sr-only">Actions</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map((row) =>
              editing(row) ? (
                <RatesRow
                  key={row.key}
                  row={row}
                  errors={errors[row.key]?.fields ?? {}}
                  onChange={(patch, field) => setValues(row.key, patch, field)}
                  action={
                    row.kind === "stored" ? (
                      <Button
                        type="button"
                        variant="ghost"
                        size="icon"
                        aria-label={`Delete ${row.values.year}`}
                        onClick={() => setDeleting(row.year)}
                      >
                        <Trash2 aria-hidden="true" />
                      </Button>
                    ) : null
                  }
                />
              ) : (
                <TableRow key={row.key} aria-label={`Rates ${row.values.year}`}>
                  <TableCell className="font-medium">{row.values.year}</TableCell>
                  <TableCell align="right" colSpan={5}>
                    <Badge variant="warning">
                      <AlertTriangle aria-hidden="true" />
                      No rates set: no estimate for {row.values.year}
                    </Badge>
                  </TableCell>
                  <TableCell>
                    <Button
                      type="button"
                      variant="ghost"
                      size="icon"
                      aria-label={`Edit ${row.values.year}`}
                      onClick={() => setOpened((keys) => [...keys, row.key])}
                    >
                      <Pencil aria-hidden="true" />
                    </Button>
                  </TableCell>
                </TableRow>
              ),
            )}
          </TableBody>
        </Table>
        {rows.length === 0 && (
          <p className="text-small text-muted-foreground">
            No rates yet. Enter rates per year from the Belastingdienst&apos;s published figures.
          </p>
        )}
        <p className="text-xs text-muted-foreground">
          Estimate = (value on 1 January − tax-free allowance, at least € 0) × deemed return × rate.
          Rates are entered as percentages between 0 and 100.
        </p>
        <ActionRow>
          <Button type="submit" disabled={saving}>
            {saving ? "Saving…" : "Save Box 3 rates"}
          </Button>
          <Button asChild variant="link" className="ml-2">
            <Link to="/box3">Open the Box 3 estimate</Link>
          </Button>
        </ActionRow>
      </form>
      <ConfirmDialog
        open={deleting !== null}
        onOpenChange={(open) => !open && setDeleting(null)}
        title={`Delete the ${deleting} rates?`}
        description={`The Box 3 estimate for ${deleting} has no rates until you enter them again.`}
        confirmLabel="Delete rates"
        pending={remove.isPending}
        pendingLabel="Deleting…"
        onConfirm={() => deleting !== null && remove.mutate({ path: { year: deleting } })}
      />
    </>
  );
}

function RatesRow({
  row,
  errors,
  onChange,
  action,
}: {
  row: Row;
  errors: Record<string, string>;
  onChange: (patch: Partial<Values>, field?: string) => void;
  action: ReactNode;
}) {
  const { values } = row;
  const label = values.year || "new year";
  const idSuffix = row.key;
  const cell = (
    name: string,
    field: string,
    value: string,
    change: (v: string) => void,
    adorn: { prefix?: string; suffix?: string; width: string; placeholder?: string },
  ) => {
    const error = errors[field];
    const errorId = `${field}-error-${idSuffix}`;
    return (
      <TableCell align="right" className="h-auto py-1.5 align-top whitespace-normal">
        <Input
          aria-label={`${name} ${label}`}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? errorId : undefined}
          inputMode="decimal"
          numeric
          prefix={adorn.prefix}
          suffix={adorn.suffix}
          placeholder={adorn.placeholder}
          className={`ml-auto h-[30px] ${adorn.width}`}
          value={value}
          onChange={(e) => change(e.target.value)}
        />
        {error && <FieldError id={errorId}>{error}</FieldError>}
      </TableCell>
    );
  };
  const yearError = errors.year;
  return (
    <TableRow aria-label={`Rates ${label}`}>
      <TableCell className="h-auto py-1.5 align-top font-medium whitespace-normal">
        {row.kind === "added" ? (
          <>
            <Input
              aria-label="Year"
              aria-invalid={yearError ? true : undefined}
              aria-describedby={yearError ? `year-error-${idSuffix}` : undefined}
              inputMode="numeric"
              numeric
              className="h-[30px] w-20"
              value={values.year}
              onChange={(e) => onChange({ year: e.target.value }, "year")}
            />
            {yearError && <FieldError id={`year-error-${idSuffix}`}>{yearError}</FieldError>}
          </>
        ) : (
          <span className="inline-block py-1">{values.year}</span>
        )}
      </TableCell>
      {cell(
        "Deemed return",
        "deemed_return",
        values.deemedReturn,
        (v) => onChange({ deemedReturn: v }, "deemed_return"),
        { suffix: "%", width: "w-[120px]" },
      )}
      {cell(
        "Tax-free allowance",
        "allowance_per_person",
        values.allowance,
        (v) => onChange({ allowance: v }, "allowance_per_person"),
        { prefix: "€", width: "w-[150px]" },
      )}
      {cell("Rate", "rate", values.rate, (v) => onChange({ rate: v }, "rate"), {
        suffix: "%",
        width: "w-[100px]",
      })}
      <TableCell className="h-auto py-1.5 align-top">
        <Switch
          aria-label={`Fiscal partner ${label}`}
          className="mt-1.5"
          checked={values.partner}
          onCheckedChange={(partner) => onChange({ partner })}
        />
      </TableCell>
      {values.partner ? (
        cell(
          "Your allocation",
          "owners_allocation",
          values.allocation,
          (v) => onChange({ allocation: v }, "owners_allocation"),
          { suffix: "%", width: "w-[100px]", placeholder: "50" },
        )
      ) : (
        <TableCell align="right" className="text-muted-foreground">
          –
        </TableCell>
      )}
      <TableCell className="h-auto py-1.5 align-top">{action}</TableCell>
    </TableRow>
  );
}

/**
 * Settings → Taxation (Box 3) (Settings-taxation): one row per year, newest first, with the years
 * without rates as "No rates set" rows; one save for every edited row; fiscal partner and the
 * owner's allocation kept (Grill Decision 12).
 */
export function TaxationSection() {
  const rates = useQuery(listBox3RatesOptions());
  const [addedKeys, setAddedKeys] = useState<string[]>([]);
  const [addCount, setAddCount] = useState(0);
  const addYear = () => {
    setAddedKeys((keys) => [`added-${addCount}`, ...keys]);
    setAddCount((n) => n + 1);
  };
  return (
    <SectionCard
      id="taxation-settings"
      title="Taxation (Box 3)"
      description="The rules for each year's Box 3 estimate. Rules change often, so enter each year's values yourself. A year without rates gets no estimate."
      busy={rates.isPending}
      actions={
        <Button variant="outline" onClick={addYear}>
          <Plus aria-hidden="true" />
          Add year
        </Button>
      }
    >
      {rates.isError ? (
        <SectionLoadError>Could not load the Box 3 rates.</SectionLoadError>
      ) : !rates.data ? (
        <SectionLoading />
      ) : (
        <RatesEditor
          list={rates.data}
          readAt={rates.dataUpdatedAt}
          addedKeys={addedKeys}
          onAddedSaved={(keys) => setAddedKeys((all) => all.filter((k) => !keys.includes(k)))}
        />
      )}
    </SectionCard>
  );
}
