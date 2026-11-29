import type {
  NegativeHoldingProblem,
  ProblemDetails,
  RecordTransactionData,
  TransactionType,
  ValidationProblem,
} from "@/api/generated";
import { parseDecimalInput } from "@/lib/decimal";
import { problemMessages } from "@/lib/problem";
import { sellRefusal } from "./refusals";

export type TransactionBody = RecordTransactionData["body"];
export type Refusal = NegativeHoldingProblem | ValidationProblem | ProblemDetails;

/** What the form holds while typing: the type and the fields as typed. */
export type Draft = {
  type: TransactionType;
  trade_date: string;
  symbol_id: string;
  quantity: string;
  price: string;
  fees: string;
  amount: string;
};

/** The fields a message can sit under, by their API names. */
export type FieldName = "trade_date" | "symbol_id" | "quantity" | "price" | "fees" | "amount";
export type FieldErrors = Partial<Record<FieldName, string>>;

/** D05 FormErrors: one plain sentence per field (the date, fees and amount ones are undrawn, W15). */
export const FIELD_MESSAGES: Record<FieldName, string> = {
  trade_date: "Choose a date.",
  symbol_id: "Choose a symbol.",
  quantity: "Enter a quantity greater than 0.",
  price: "Enter a price greater than 0.",
  fees: "Enter fees of 0 or more.",
  amount: "Enter an amount greater than 0.",
};

export const isTrade = (type: TransactionType) => type === "buy" || type === "sell";

/** Dutch number rules (shared with Settings): "1.500" is 1500, "61,23" is 61.23. Text that is not
 * a number goes on as typed so the server refuses it; the server also rounds. */
const decimal = (value: string) => parseDecimalInput(value) ?? value.trim();

// parseDecimalInput gives "-?digits(.digits)": the sign and the digits tell the range.
const positive = (value: string) => {
  const n = parseDecimalInput(value);
  return n !== null && !n.startsWith("-") && /[1-9]/.test(n);
};
const zeroOrMore = (value: string) => {
  if (value.trim() === "") return true;
  const n = parseDecimalInput(value);
  return n !== null && (!n.startsWith("-") || !/[1-9]/.test(n));
};

/** The fields the form refuses before asking the server: missing, not a number, or not above 0. */
export function draftErrors(d: Draft): FieldErrors {
  const failed: FieldName[] = [];
  if (d.trade_date === "") failed.push("trade_date");
  if (d.type !== "fee" && d.symbol_id === "") failed.push("symbol_id");
  if (isTrade(d.type)) {
    if (!positive(d.quantity)) failed.push("quantity");
    if (!positive(d.price)) failed.push("price");
    if (!zeroOrMore(d.fees)) failed.push("fees");
  } else if (!positive(d.amount)) {
    failed.push("amount");
  }
  return Object.fromEntries(failed.map((name) => [name, FIELD_MESSAGES[name]]));
}

export function toBody(d: Draft): TransactionBody {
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
      return { ...base, type: "fee", symbol_id: d.symbol_id || null, amount: decimal(d.amount) };
  }
}

const isNegativeHolding = (error: Refusal | null): error is NegativeHoldingProblem =>
  !!error && "type" in error && error.type === "negative-holding" && "held" in error;

/** The oversell sentence of a refusal, or null when it is not a negative holding. */
export const oversellOf = (error: Refusal | null) =>
  isNegativeHolding(error) ? sellRefusal(error) : null;

const UNKNOWN_FIELD = "The transaction could not be saved. Check the fields and try again.";

const isFieldName = (key: string): key is FieldName => key in FIELD_MESSAGES;

/**
 * A refused save in plain words: a negative holding under Quantity, a field problem as that
 * field's sentence (never the validator's text), anything else as one form-level message.
 */
export function refusalMessages(error: Refusal | null): { fields: FieldErrors; form?: string } {
  const oversell = oversellOf(error);
  if (oversell) return { fields: { quantity: oversell } };
  const { fields, form } = problemMessages(error);
  const known: FieldErrors = {};
  let unknown: string | undefined;
  for (const [key, message] of Object.entries(fields)) {
    // A problem with the whole body is the domain's own sentence; any other field gets ours.
    if (isFieldName(key)) known[key] = FIELD_MESSAGES[key];
    else unknown ??= key === "body" ? message : UNKNOWN_FIELD;
  }
  return { fields: known, form: form ?? unknown };
}
