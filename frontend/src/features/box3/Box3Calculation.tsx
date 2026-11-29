import { useId } from "react";
import type { Box3EstimateResponse } from "@/api/generated";
import { Badge } from "@/components/ui/badge";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { formatAmount, formatDate, formatMoney, formatMoneyWhole, formatRate } from "@/lib/format";
import { isZero } from "@/lib/tone";
import { missingOf, taxFigures, type Missing, type TaxFigures } from "./box3";

type Step = { title: string; sub: string; amount: string | null; caption: string };

const WAITING: Record<Missing, (year: number) => string> = {
  rates: (year) => `Needs the ${year} rates`,
  date: () => "Not available yet",
  price: () => "Needs a price for every holding",
};

function stepsOf(data: Box3EstimateResponse, tax: TaxFigures | null, missing: Missing | null) {
  const { rates, year } = data;
  const partner = rates?.fiscal_partner === true;
  const day = formatDate(data.value_date);
  const wait = WAITING[missing ?? "rates"](year);
  const value = formatMoney(data.value_on_1_january);
  const steps: Step[] = [
    {
      title: `Value on ${day}`,
      sub: !data.value_date_reached
        ? "Not available yet"
        : missing === "price"
          ? "Total of the priced holdings"
          : "Total of the holdings table",
      amount: data.value_date_reached ? value : null,
      caption: "Value",
    },
    {
      title: partner
        ? "Subtract the tax-free allowance (you and your fiscal partner)"
        : "Subtract the tax-free allowance",
      sub: tax
        ? `${value} − ${formatMoney(tax.household_allowance)}, never below ${formatMoneyWhole("0")}`
        : wait,
      amount: tax && formatMoney(tax.base),
      caption: "Base",
    },
    {
      title: "Apply the deemed return",
      sub: tax && rates ? `${formatMoney(tax.base)} × ${formatRate(rates.deemed_return)}` : wait,
      amount: tax && formatMoney(tax.deemed_return_amount),
      caption: "Deemed return",
    },
    {
      title: "Apply the tax rate",
      sub:
        tax && rates
          ? `${formatMoney(tax.deemed_return_amount)} × ${formatRate(rates.rate)}`
          : wait,
      amount: tax && formatMoney(tax.household_tax),
      caption: partner ? "Household tax" : "Tax",
    },
  ];
  if (partner) {
    // Undrawn (W15): the owner's share of the household tax, as a fifth step.
    steps.push({
      title: "Your share",
      sub:
        tax && rates
          ? `${formatMoney(tax.household_tax)} × ${formatRate(rates.owners_allocation)}`
          : wait,
      amount: tax && formatMoney(tax.owners_share),
      caption: "Your tax",
    });
  }
  return steps;
}

function resultNote(data: Box3EstimateResponse, missing: Missing | null) {
  if (missing === "rates") return `Add the ${data.year} rates to get one`;
  if (missing === "date") return `Available once ${formatDate(data.value_date)} has passed`;
  if (missing === "price") return "Not available while a price is missing";
  return data.rates?.fiscal_partner
    ? "Your share. Estimate only, not an assessment"
    : "Estimate only, not an assessment";
}

function helpLine(data: Box3EstimateResponse, tax: TaxFigures | null, missing: Missing | null) {
  const { rates } = data;
  if (tax && rates) {
    // Below the allowance the base is clamped to 0, so "(value − allowance) × ..." would not add up.
    if (isZero(tax.base))
      return `Check by hand: the value (${formatAmount(data.value_on_1_january)}) is not above the allowance (${formatAmount(tax.household_allowance)}), so the base is ${formatAmount(tax.base)} and the tax is ${formatAmount(tax.household_tax)}. Steps are shown rounded to cents; the tax is rounded once, at the end.`;
    return `Check by hand: (${formatAmount(data.value_on_1_january)} − ${formatAmount(tax.household_allowance)}) × ${formatRate(rates.deemed_return)} × ${formatRate(rates.rate)} = ${formatAmount(tax.household_tax)}. Steps are shown rounded to cents; the tax is rounded once, at the end.`;
  }
  if (missing === "rates") return "No tax is shown for a year without rates.";
  if (missing === "date") return `No tax is shown until ${formatDate(data.value_date)} has passed.`;
  return "No tax is shown while a price is missing.";
}

function StepRow({ n, step }: { n: number; step: Step }) {
  return (
    <li className="grid grid-cols-[24px_minmax(0,1fr)_auto] items-start gap-3 border-t border-border py-3 first:border-t-0 first:pt-0">
      <span className="tnum grid size-6 place-items-center rounded-full border border-input bg-card text-xs font-medium">
        {n}
      </span>
      <div>
        <div className="font-medium">{step.title}</div>
        <div className="tnum text-small text-muted-foreground">{step.sub}</div>
      </div>
      <div className="text-right">
        <div
          className={`tnum text-[15px] leading-[22px] font-semibold ${step.amount === null ? "text-muted-foreground" : ""}`}
        >
          {step.amount ?? "—"}
        </div>
        <div className="text-caption text-muted-foreground">{step.caption}</div>
      </div>
    </li>
  );
}

/** D07: the four numbered steps from the value to the estimated tax, then the result box. */
export function Box3Calculation({ data }: { data: Box3EstimateResponse }) {
  const titleId = useId();
  const resultId = useId();
  const tax = taxFigures(data);
  const missing = missingOf(data);
  const steps = stepsOf(data, tax, missing);
  return (
    <Card aria-labelledby={titleId} className="gap-4 pb-5">
      <CardHeader>
        <CardTitle id={titleId}>Calculation</CardTitle>
        <CardDescription>
          (Value on 1 jan − tax-free allowance, at least € 0) × deemed return × rate
        </CardDescription>
      </CardHeader>
      <ol className="px-5">
        {steps.map((step, i) => (
          <StepRow key={step.title} n={i + 1} step={step} />
        ))}
      </ol>
      <div
        role="group"
        aria-labelledby={resultId}
        className="mx-5 flex items-center justify-between gap-4 rounded-lg border border-border bg-muted p-4"
      >
        <div>
          <div id={resultId} className="flex items-center gap-2 font-semibold">
            Estimated tax {data.year}
            <Badge variant="info">Estimate</Badge>
          </div>
          <div className="mt-0.5 text-small text-muted-foreground">{resultNote(data, missing)}</div>
        </div>
        <div className={`tnum text-kpi whitespace-nowrap ${tax ? "" : "text-muted-foreground"}`}>
          {tax ? formatMoney(tax.owners_share) : "No estimate"}
        </div>
      </div>
      <p className="px-5 text-caption text-muted-foreground">{helpLine(data, tax, missing)}</p>
    </Card>
  );
}
