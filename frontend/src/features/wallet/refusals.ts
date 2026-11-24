import { formatDate, formatShares } from "@/lib/format";

/** D05's oversell sentence, built from the structured negative-holding fields. */
export function oversellMessage(error: {
  held: string;
  requested: string;
  trade_date: string;
}): string {
  const { held, requested, trade_date } = error;
  return `You hold ${formatShares(held)} shares on ${formatDate(trade_date)}; you can't sell ${formatShares(requested)}.`;
}
