import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useId, useRef, useState } from "react";
import {
  editTransaction,
  previewTransaction,
  recordTransaction,
  type NegativeHoldingProblem,
  type ProblemDetails,
  type RecordTransactionData,
  type TransactionResponse,
  type TransactionType,
  type ValidationProblem,
} from "@/api/generated";
import { listSymbolsOptions } from "@/api/generated/@tanstack/react-query.gen";
import { FormField } from "@/components/FormField";
import { Button } from "@/components/ui/button";
import { formatMoney, formatShares } from "@/lib/format";
import { problemMessages } from "@/lib/problem";
import { refreshLedgerViews } from "./ledgerViews";
import { TYPE_LABELS } from "./transactions";

type Refusal = NegativeHoldingProblem | ValidationProblem | ProblemDetails;

/** The form-level message and the per-field messages of a refused save. */
function refusalMessages(error: Refusal | null): { fields: Record<string, string>; form?: string } {
  if (error && "type" in error && error.type === "negative-holding" && "held" in error) {
    // D05's sentence, built from the structured fields (never the server's detail text).
    return {
      fields: {},
      form: `You hold ${formatShares(error.held)} shares; you can't sell ${formatShares(error.requested)}.`,
    };
  }
  const { fields, form } = problemMessages(error);
  const { body, ...rest } = fields;
  return { fields: rest, form: form ?? body };
}

export type TransactionBody = RecordTransactionData["body"];

/** What the form starts with, as the API's strings. Edit mode needs `id`. */
export type TransactionFormValues = {
  id?: string;
  type?: TransactionType;
  trade_date?: string;
  symbol_id?: string | null;
  quantity?: string | null;
  price?: string | null;
  fees?: string | null;
  amount?: string | null;
};

type Draft = {
  type: TransactionType;
  trade_date: string;
  symbol_id: string;
  quantity: string;
  price: string;
  fees: string;
  amount: string;
};

const selectClass =
  "h-9 w-full rounded-md border border-input bg-card px-3 text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 disabled:opacity-50";

/** Input shape only: trims, and takes a Dutch decimal comma. The server parses and rounds. */
const decimal = (value: string) => value.trim().replace(",", ".");

function toBody(d: Draft): TransactionBody {
  const base = { trade_date: d.trade_date };
  switch (d.type) {
    case "buy":
    case "sell":
      return {
        ...base,
        type: d.type,
        symbol_id: d.symbol_id,
        quantity: decimal(d.quantity),
        price: decimal(d.price),
        fees: decimal(d.fees) || "0",
      };
    case "dividend":
      return { ...base, type: "dividend", symbol_id: d.symbol_id, amount: decimal(d.amount) };
    case "fee":
      return {
        ...base,
        type: "fee",
        symbol_id: d.symbol_id || null,
        amount: decimal(d.amount),
      };
  }
}

function SelectField({
  label,
  options,
  placeholder,
  error,
  ...props
}: {
  label: string;
  options: string[][];
  placeholder?: string;
  error?: string;
} & React.ComponentProps<"select">) {
  const id = useId();
  const errorId = `${id}-error`;
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      <select
        id={id}
        className={selectClass}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        {...props}
      >
        {placeholder !== undefined && <option value="">{placeholder}</option>}
        {options.map(([value, text]) => (
          <option key={value} value={value}>
            {text}
          </option>
        ))}
      </select>
      {error && (
        <p id={errorId} className="text-xs text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}

const PREVIEW_DELAY_MS = 300;

/** The amount the server would store for a buy or sell, asked for as the values change.
 * Nothing is computed here; a refused preview shows no amount (the save shows the refusal). */
function usePreviewAmount(draft: Draft, editingId: string | undefined): string | null {
  const [amount, setAmount] = useState<string | null>(null);
  const { type, trade_date, symbol_id, quantity, price, fees } = draft;
  const ready = (type === "buy" || type === "sell") && trade_date && symbol_id && quantity && price;
  useEffect(() => {
    if (!ready) return;
    let current = true;
    const timer = setTimeout(async () => {
      const body = toBody({ type, trade_date, symbol_id, quantity, price, fees, amount: "" });
      const answer = await previewTransaction({
        body,
        query: editingId ? { transaction_id: editingId } : undefined,
      }).catch(() => undefined);
      if (current) setAmount(answer?.data?.amount ?? null);
    }, PREVIEW_DELAY_MS);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [ready, type, trade_date, symbol_id, quantity, price, fees, editingId]);
  return ready ? amount : null;
}

const FOCUSABLE = "input:not(:disabled), select:not(:disabled), button:not(:disabled)";

/** Focus enters the sheet on open (the first enabled field) and goes back to the opener on close. */
function useSheetFocus(sheet: React.RefObject<HTMLDivElement | null>) {
  useEffect(() => {
    const opener = document.activeElement;
    sheet.current?.querySelector<HTMLElement>(FOCUSABLE)?.focus();
    return () => {
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus();
    };
  }, [sheet]);
}

/** Escape closes; Tab wraps at the ends so focus never leaves the sheet. */
function sheetKeys(sheet: HTMLElement, event: React.KeyboardEvent, onClose: () => void) {
  if (event.key === "Escape") return onClose();
  if (event.key !== "Tab") return;
  const items = Array.from(sheet.querySelectorAll<HTMLElement>(FOCUSABLE));
  const [first, last] = [items[0], items[items.length - 1]];
  if (!first || !last) return;
  const edge = event.shiftKey ? first : last;
  if (document.activeElement === edge || !sheet.contains(document.activeElement)) {
    event.preventDefault();
    (event.shiftKey ? last : first).focus();
  }
}

export function TransactionFormSheet({
  mode,
  lockedType,
  initialValues,
  onSaved,
  onSubmit,
  onClose,
}: {
  mode: "add" | "edit";
  lockedType?: TransactionType;
  initialValues?: TransactionFormValues;
  onSaved?: (saved: TransactionResponse) => void;
  /** Replaces the default `POST /transactions` / `PUT /transactions/{id}` call. */
  onSubmit?: (body: TransactionBody) => Promise<unknown> | unknown;
  onClose: () => void;
}) {
  const titleId = useId();
  const sheet = useRef<HTMLDivElement>(null);
  useSheetFocus(sheet);
  const queryClient = useQueryClient();
  const symbols = useQuery(listSymbolsOptions({ query: { limit: 100 } }));
  const [draft, setDraft] = useState<Draft>({
    type: lockedType ?? initialValues?.type ?? "buy",
    trade_date: initialValues?.trade_date ?? "",
    symbol_id: initialValues?.symbol_id ?? "",
    quantity: initialValues?.quantity ?? "",
    price: initialValues?.price ?? "",
    fees: initialValues?.fees ?? "",
    amount: initialValues?.amount ?? "",
  });
  const set = (patch: Partial<Draft>) => setDraft((d) => ({ ...d, ...patch }));
  // `field` is the API's field name, which the refusals are keyed by.
  const bind = (name: keyof Draft, field: string) => ({
    value: draft[name],
    error: errors[field],
    onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
      set({ [name]: e.target.value }),
  });

  const save = useMutation<TransactionResponse | undefined, Refusal, TransactionBody>({
    mutationFn: async (body) => {
      if (onSubmit) {
        await onSubmit(body);
        return undefined;
      }
      if (mode === "edit" && initialValues?.id) {
        const { data } = await editTransaction({
          path: { transaction_id: initialValues.id },
          body,
          throwOnError: true,
        });
        return data;
      }
      const { data } = await recordTransaction({ body, throwOnError: true });
      return data;
    },
    onSuccess: async (saved) => {
      await refreshLedgerViews(queryClient);
      if (saved) onSaved?.(saved);
      onClose();
    },
  });
  const previewAmount = usePreviewAmount(draft, mode === "edit" ? initialValues?.id : undefined);
  const { fields: errors, form: formError } = refusalMessages(save.error);

  const trade = draft.type === "buy" || draft.type === "sell";
  return (
    <div
      ref={sheet}
      role="dialog"
      aria-modal="true"
      aria-labelledby={titleId}
      className="fixed inset-0 z-50 flex justify-end bg-black/40"
      onKeyDown={(e) => sheet.current && sheetKeys(sheet.current, e, onClose)}
    >
      <form
        className="flex h-full w-full max-w-md flex-col gap-4 overflow-y-auto border-l bg-card p-6 shadow-lg"
        noValidate
        onSubmit={(e) => {
          e.preventDefault();
          save.mutate(toBody(draft));
        }}
      >
        <h2 id={titleId} className="text-lg font-semibold">
          {mode === "add" ? "Add transaction" : "Edit transaction"}
        </h2>
        {formError && (
          <p role="alert" className="text-sm text-destructive">
            {formError}
          </p>
        )}
        <SelectField
          label="Type"
          disabled={mode === "edit" || !!lockedType}
          options={Object.entries(TYPE_LABELS)}
          {...bind("type", "type")}
        />
        <FormField label="Date" type="date" {...bind("trade_date", "trade_date")} />
        <SelectField
          label={draft.type === "fee" ? "Symbol (optional)" : "Symbol"}
          disabled={mode === "edit"}
          placeholder={draft.type === "fee" ? "None" : "Choose a Symbol"}
          options={(symbols.data?.items ?? []).map((s) => [s.id, s.name])}
          {...bind("symbol_id", "symbol_id")}
        />
        {trade && (
          <>
            <FormField label="Quantity" inputMode="decimal" {...bind("quantity", "quantity")} />
            <FormField label="Price" inputMode="decimal" {...bind("price", "price")} />
            <FormField label="Fees" inputMode="decimal" {...bind("fees", "fees")} />
            {previewAmount !== null && (
              <p className="flex justify-between text-sm">
                <span className="font-medium">Amount</span>
                <output data-testid="preview-amount">{formatMoney(previewAmount)}</output>
              </p>
            )}
          </>
        )}
        {!trade && <FormField label="Amount" inputMode="decimal" {...bind("amount", "amount")} />}
        <div className="mt-auto flex justify-end gap-2">
          <Button type="button" variant="outline" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" disabled={save.isPending}>
            Save
          </Button>
        </div>
      </form>
    </div>
  );
}
