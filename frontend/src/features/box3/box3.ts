import type { Box3EstimateResponse } from "@/api/generated";

/** Where the rates are edited (Settings, taxation section). */
export const SETTINGS = { to: "/settings", search: { section: "taxation" } } as const;

/** The tax figures the API leaves null when there is no estimate. */
export type TaxFigures = {
  base: string;
  deemed_return_amount: string;
  household_allowance: string;
  household_tax: string;
  owners_share: string;
};

/** The tax figures when the API gave all of them, else null (no rates, 1 January ahead, a price missing). */
export function taxFigures(data: Box3EstimateResponse): TaxFigures | null {
  const { base, deemed_return_amount, household_allowance, household_tax, owners_share } = data;
  if (
    base === null ||
    deemed_return_amount === null ||
    household_allowance === null ||
    household_tax === null ||
    owners_share === null
  ) {
    return null;
  }
  return { base, deemed_return_amount, household_allowance, household_tax, owners_share };
}

/** Why there is no estimate, by what is missing first: the rates, then the date, then a price. */
export type Missing = "rates" | "date" | "price";

export function missingOf(data: Box3EstimateResponse): Missing | null {
  if (data.rates === null) return "rates";
  if (!data.value_date_reached) return "date";
  if (data.no_tax_reason === "price_missing") return "price";
  return null;
}

export const symbolLabel = (l: { ticker: string | null; name: string | null; symbol_id: string }) =>
  l.ticker ?? l.name ?? l.symbol_id;
