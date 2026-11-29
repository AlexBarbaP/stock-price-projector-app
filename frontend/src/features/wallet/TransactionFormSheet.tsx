import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarDays, Check } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";
import {
  editTransaction,
  previewTransaction,
  recordTransaction,
  type TransactionResponse,
  type TransactionType,
} from "@/api/generated";
import { getHoldingOptions } from "@/api/generated/@tanstack/react-query.gen";
import { AdviceNotice } from "@/components/AdviceNotice";
import { Field, FormField } from "@/components/FormField";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { SegmentedControl } from "@/components/ui/segmented-control";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Sheet, SheetContent } from "@/components/ui/sheet";
import { todayInput } from "@/lib/dateInput";
import { showDecimalInput } from "@/lib/decimal";
import { formatAmount, formatMoney, formatPrice, formatShares } from "@/lib/format";
import { refreshLedgerViews } from "./ledgerViews";
import {
  draftErrors,
  isTrade,
  oversellOf,
  refusalMessages,
  toBody,
  type Draft,
  type FieldErrors,
  type FieldName,
  type Refusal,
  type TransactionBody,
} from "./transactionForm";
import { TYPE_LABELS } from "./transactions";
import { useAllSymbols } from "./useAllSymbols";

export type { TransactionBody } from "./transactionForm";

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

const TYPE_OPTIONS = (Object.keys(TYPE_LABELS) as TransactionType[]).map((value) => ({
  value,
  label: TYPE_LABELS[value],
}));
/** Radix Select needs a non-empty value for the Fee form's "no Symbol" choice. */
const NO_SYMBOL = "none";
const DASH = "—";
const PREVIEW_DELAY_MS = 300;

type Preview = { amount: string | null; oversell: string | null };
const NO_PREVIEW: Preview = { amount: null, oversell: null };

/** The server's answer for a buy or sell, asked for as the values change: the amount it would
 * store, or its oversell refusal. Nothing is computed here. */
function usePreview(draft: Draft, editingId: string | undefined): Preview {
  const [answer, setAnswer] = useState<{ key: string } & Preview>({ key: "", ...NO_PREVIEW });
  const ready =
    isTrade(draft.type) && Object.keys(draftErrors(draft)).length === 0 && draft.symbol_id !== "";
  // The answer belongs to the values it was asked for: while they change it no longer shows.
  const body = ready ? toBody(draft) : null;
  const key = JSON.stringify([body, editingId ?? null]);
  useEffect(() => {
    // `key` stands for `body` and `editingId`: the effect reads them back from it.
    const [asked, askedId] = JSON.parse(key) as [TransactionBody | null, string | null];
    if (!asked) return;
    let current = true;
    const timer = setTimeout(async () => {
      const reply = await previewTransaction({
        body: asked,
        query: askedId ? { transaction_id: askedId } : undefined,
      }).catch(() => undefined);
      if (!current) return;
      const oversell = oversellOf((reply?.error as Refusal | undefined) ?? null);
      setAnswer({ key, amount: reply?.data?.amount ?? null, oversell });
    }, PREVIEW_DELAY_MS);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [key]);
  return ready && answer.key === key ? answer : NO_PREVIEW;
}

/**
 * The shares held of the chosen Symbol on the trade date, from its Holding ("640"), without the
 * Transaction being edited (sent only for a sell edit: its old shares are what the edit replaces,
 * while an edited buy's own shares stay in the holding): the holding the oversell refusal names.
 * Nothing when none is held.
 */
function useHeldShares(
  symbolId: string,
  tradeDate: string,
  editingId: string | undefined,
): string | undefined {
  const holding = useQuery({
    ...getHoldingOptions({
      path: { symbol_id: symbolId },
      query: { on: tradeDate || undefined, leaving_out: editingId },
    }),
    enabled: symbolId !== "",
    retry: false,
  });
  if (symbolId === "" || !holding.data) return undefined;
  return formatShares(holding.data.shares);
}

/** "You hold 640 shares." under the Symbol of an add or edit sheet. */
const heldSentence = (shares: string | undefined) =>
  shares === undefined ? undefined : `You hold ${shares} ${shares === "1" ? "share" : "shares"}.`;

/** What a suggested sale from the plan tells the sheet: its month and the sale as suggested. */
export type RecordSaleContext = {
  /** The plan month's name, "November". */
  month: string;
  suggestion: { shares: string; limit_price: string; amount: string };
};

const SALE_FOOTNOTE =
  "Saved as a sell transaction in your wallet. Net proceeds after fees count toward your yearly target, and the plan recalculates.";

/** D09 Record-sale: the suggestion the form was prefilled from, with the advice notice. */
function SuggestionBox({ suggestion }: { suggestion: RecordSaleContext["suggestion"] }) {
  const shares = formatShares(suggestion.shares);
  return (
    <div
      data-testid="suggestion"
      className="flex flex-col gap-2 rounded-md bg-muted p-3 text-small"
    >
      <p>
        <span className="text-muted-foreground">Suggested:</span> sell{" "}
        <b>
          {shares} {shares === "1" ? "share" : "shares"}
        </b>{" "}
        at limit <b>{formatPrice(suggestion.limit_price)}</b>{" "}
        <span className="text-muted-foreground">≈ {formatMoney(suggestion.amount)}</span>
      </p>
      <AdviceNotice variant="inline" />
    </div>
  );
}

type Wording = { title: string; subtitle: string; submit: string };

function wordingOf(
  mode: "add" | "edit",
  lockedType: TransactionType | undefined,
  recordSale: RecordSaleContext | undefined,
): Wording {
  if (mode === "edit") {
    // Undrawn (W15): the edit sheet.
    return {
      title: "Edit transaction",
      subtitle: "The type and symbol stay as recorded; change the rest.",
      submit: "Save changes",
    };
  }
  if (lockedType) {
    return {
      title: "Record sale",
      subtitle: recordSale
        ? `Prefilled from the ${recordSale.month} plan. Change what differs from your broker's fill.`
        : "Change what differs from your broker's fill.",
      submit: "Record sale",
    };
  }
  return {
    title: "Add transaction",
    subtitle: "Choose the type first; the fields change with it.",
    submit: "Add transaction",
  };
}

const startDraft = (
  mode: "add" | "edit",
  lockedType: TransactionType | undefined,
  v: TransactionFormValues | undefined,
): Draft => ({
  type: lockedType ?? v?.type ?? "buy",
  trade_date: v?.trade_date ?? (mode === "add" ? todayInput() : ""),
  symbol_id: v?.symbol_id ?? "",
  quantity: showDecimalInput(v?.quantity ?? ""),
  price: showDecimalInput(v?.price ?? ""),
  fees: showDecimalInput(v?.fees ?? ""),
  amount: showDecimalInput(v?.amount ?? ""),
});

/** Which errors show: a field's own once it was left, all of them once a save was tried. */
function useShownErrors(draft: Draft) {
  const [attempted, setAttempted] = useState(false);
  const [left, setLeft] = useState<FieldName[]>([]);
  const errors = draftErrors(draft);
  const shown: FieldErrors = Object.fromEntries(
    Object.entries(errors).filter(([name]) => attempted || left.includes(name as FieldName)),
  );
  const leave = (name: FieldName) =>
    setLeft((names) => (names.includes(name) ? names : [...names, name]));
  return { errors, shown, attempt: () => setAttempted(true), leave };
}

function SymbolField({
  draft,
  disabled,
  error,
  help,
  onChange,
}: {
  draft: Draft;
  disabled: boolean;
  error?: string;
  help?: string;
  onChange: (symbolId: string) => void;
}) {
  const symbols = useAllSymbols();
  const fee = draft.type === "fee";
  return (
    <Field label={fee ? "Symbol (optional)" : "Symbol"} hint={help} error={error}>
      {(control) => (
        <Select
          value={draft.symbol_id}
          disabled={disabled}
          onValueChange={(value) => onChange(value === NO_SYMBOL ? "" : value)}
        >
          <SelectTrigger {...control} icon="chevrons">
            <SelectValue placeholder={fee ? "None" : "Choose a symbol"} />
          </SelectTrigger>
          <SelectContent>
            {fee && <SelectItem value={NO_SYMBOL}>None</SelectItem>}
            {symbols.map((s) => (
              <SelectItem key={s.id} value={s.id}>
                {`${s.name} · ${s.isin}`}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      )}
    </Field>
  );
}

const euro = (field: ReturnType<typeof bindField>) => ({
  ...field,
  prefix: "€",
  numeric: true,
  inputMode: "decimal" as const,
});

function bindField(
  draft: Draft,
  name: FieldName,
  errors: FieldErrors,
  set: (patch: Partial<Draft>) => void,
  leave: (name: FieldName) => void,
) {
  return {
    value: draft[name],
    error: errors[name],
    onChange: (e: React.ChangeEvent<HTMLInputElement>) => set({ [name]: e.target.value }),
    onBlur: () => leave(name),
  };
}

/** D05 Add transaction sheet (also edit and Record sale): the type first, then its fields. */
export function TransactionFormSheet({
  mode,
  lockedType,
  recordSale,
  initialValues,
  onSaved,
  onSubmit,
  onClose,
}: {
  mode: "add" | "edit";
  lockedType?: TransactionType;
  /** A suggested sale from the plan: the sheet is laid out as the designed Record sale. */
  recordSale?: RecordSaleContext;
  initialValues?: TransactionFormValues;
  /** Called after every save; `saved` is undefined when `onSubmit` made the save. */
  onSaved?: (saved: TransactionResponse | undefined) => void;
  /** Replaces the default `POST /transactions` / `PUT /transactions/{id}` call. */
  onSubmit?: (body: TransactionBody) => Promise<unknown> | unknown;
  onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const body = useRef<HTMLFormElement>(null);
  const [draft, setDraft] = useState<Draft>(() => startDraft(mode, lockedType, initialValues));
  const { errors, shown, attempt, leave } = useShownErrors(draft);

  const save = useMutation<TransactionResponse | undefined, Refusal, TransactionBody>({
    mutationFn: async (sent) => {
      if (onSubmit) {
        await onSubmit(sent);
        return undefined;
      }
      if (mode === "edit" && initialValues?.id) {
        const { data } = await editTransaction({
          path: { transaction_id: initialValues.id },
          body: sent,
          throwOnError: true,
        });
        return data;
      }
      const { data } = await recordTransaction({ body: sent, throwOnError: true });
      return data;
    },
    onSuccess: async (saved) => {
      await refreshLedgerViews(queryClient);
      onSaved?.(saved);
      onClose();
    },
  });
  const set = (patch: Partial<Draft>) => {
    if (save.isError) save.reset();
    setDraft((d) => ({ ...d, ...patch }));
  };
  const preview = usePreview(draft, mode === "edit" ? initialValues?.id : undefined);
  const refused = refusalMessages(save.error);
  const fieldErrors: FieldErrors = {
    ...refused.fields,
    ...shown,
    ...(preview.oversell ? { quantity: preview.oversell } : {}),
  };
  const blocked = Object.keys(fieldErrors).length > 0;
  const held = useHeldShares(
    draft.symbol_id,
    draft.trade_date,
    mode === "edit" && draft.type === "sell" ? initialValues?.id : undefined,
  );

  const submit = () => {
    attempt();
    if (Object.keys(errors).length > 0 || preview.oversell) return;
    save.mutate(toBody(draft));
  };
  const bind = (name: FieldName) => bindField(draft, name, fieldErrors, set, leave);
  const wording = wordingOf(mode, lockedType, recordSale);
  const typeLocked = mode === "edit" || !!lockedType;

  return (
    <Sheet open onOpenChange={(open) => !open && onClose()}>
      <SheetContent
        title={wording.title}
        subtitle={wording.subtitle}
        onOpenAutoFocus={(event) => {
          event.preventDefault();
          const first = typeLocked
            ? body.current?.querySelector<HTMLElement>("input")
            : body.current?.querySelector<HTMLElement>('[role="radio"][aria-checked="true"]');
          first?.focus();
        }}
        footer={
          <>
            <Button type="button" variant={recordSale ? "outline" : "secondary"} onClick={onClose}>
              Cancel
            </Button>
            <Button
              type="button"
              disabled={save.isPending || (blocked && !recordSale)}
              onClick={submit}
            >
              {recordSale && <Check aria-hidden="true" />}
              {wording.submit}
            </Button>
          </>
        }
      >
        <form
          ref={body}
          className="flex flex-col gap-4"
          noValidate
          onSubmit={(e) => {
            e.preventDefault();
            submit();
          }}
        >
          {refused.form && <Alert tone="error">{refused.form}</Alert>}
          {recordSale ? (
            <RecordSaleFields
              recordSale={recordSale}
              draft={draft}
              bind={bind}
              held={held}
              symbolError={fieldErrors.symbol_id}
              onSymbol={(symbol_id) => {
                leave("symbol_id");
                set({ symbol_id });
              }}
            />
          ) : (
            <>
              <TypeField
                value={draft.type}
                disabled={typeLocked}
                onChange={(type) => set({ type })}
              />
              <FormField
                label="Date"
                type="date"
                prefix={<CalendarDays aria-hidden="true" className="size-4" />}
                {...bind("trade_date")}
              />
              <SymbolField
                draft={draft}
                disabled={mode === "edit"}
                error={fieldErrors.symbol_id}
                help={heldSentence(held)}
                onChange={(symbol_id) => {
                  leave("symbol_id");
                  set({ symbol_id });
                }}
              />
              {isTrade(draft.type) ? (
                <div className="grid grid-cols-2 items-start gap-4">
                  <FormField
                    label="Quantity"
                    numeric
                    inputMode="decimal"
                    placeholder="0"
                    {...bind("quantity")}
                  />
                  <FormField label="Price" placeholder="0,00" {...euro(bind("price"))} />
                  <FormField
                    label="Fees"
                    placeholder="0,00"
                    hint="Optional."
                    {...euro(bind("fees"))}
                  />
                  <FormField
                    label="Amount"
                    prefix="€"
                    numeric
                    disabled
                    hint="Calculated by the server from quantity and price."
                    value={preview.amount === null ? DASH : formatAmount(preview.amount)}
                  />
                </div>
              ) : (
                <FormField label="Amount" hint={amountHelp(draft.type)} {...euro(bind("amount"))} />
              )}
            </>
          )}
        </form>
      </SheetContent>
    </Sheet>
  );
}

/** D09 Record-sale: Symbol, Shares and Price per share, Date and Fees, then what saving does. */
function RecordSaleFields({
  recordSale,
  draft,
  bind,
  held,
  symbolError,
  onSymbol,
}: {
  recordSale: RecordSaleContext;
  draft: Draft;
  bind: (name: FieldName) => ReturnType<typeof bindField>;
  held: string | undefined;
  symbolError: string | undefined;
  onSymbol: (symbolId: string) => void;
}) {
  const suggested = `Suggested ${formatShares(recordSale.suggestion.shares)}.`;
  return (
    <>
      <SuggestionBox suggestion={recordSale.suggestion} />
      <SymbolField draft={draft} disabled={false} error={symbolError} onChange={onSymbol} />
      <div className="grid grid-cols-2 items-start gap-4">
        <FormField
          label="Shares"
          numeric
          inputMode="decimal"
          hint={held === undefined ? suggested : `${suggested} You hold ${held}.`}
          {...bind("quantity")}
        />
        <FormField
          label="Price per share"
          hint="The limit price. Enter the actual fill price if it differs."
          {...euro(bind("price"))}
        />
      </div>
      <div className="grid grid-cols-2 items-start gap-4">
        <FormField
          label="Date"
          type="date"
          prefix={<CalendarDays aria-hidden="true" className="size-4" />}
          {...bind("trade_date")}
        />
        <FormField label="Fees" hint="Broker costs for this order." {...euro(bind("fees"))} />
      </div>
      <p className="border-t border-border pt-3 text-xs text-muted-foreground">{SALE_FOOTNOTE}</p>
    </>
  );
}

/** The dividend help is D05's; the fee help is undrawn (W15). */
const amountHelp = (type: TransactionType): ReactNode =>
  type === "dividend" ? "The dividend amount received, in euro." : "The fee charged, in euro.";

function TypeField({
  value,
  disabled,
  onChange,
}: {
  value: TransactionType;
  disabled: boolean;
  onChange: (type: TransactionType) => void;
}) {
  return (
    <div className="flex flex-col gap-1.5">
      <span className="text-small leading-[18px] font-medium">Type</span>
      <SegmentedControl
        aria-label="Transaction type"
        options={TYPE_OPTIONS}
        value={value}
        disabled={disabled}
        onValueChange={onChange}
        className="flex w-full [&>*]:flex-1"
      />
    </div>
  );
}
