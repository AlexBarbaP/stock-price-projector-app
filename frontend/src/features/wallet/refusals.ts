import { formatDate, formatShares } from "@/lib/format";

type NegativeHolding = { held: string; requested: string; trade_date: string };

/** D05 Oversell, under Quantity: "You hold 40 shares; you can't sell 55." */
export function sellRefusal({ held, requested }: NegativeHolding): string {
  return `You hold ${formatShares(held)} shares; you can't sell ${formatShares(requested)}.`;
}

/** A refused delete (undrawn, W15): the sentence with the date the holding would go negative. */
export function oversellMessage({ held, requested, trade_date }: NegativeHolding): string {
  return `You hold ${formatShares(held)} shares on ${formatDate(trade_date)}; you can't sell ${formatShares(requested)}.`;
}
