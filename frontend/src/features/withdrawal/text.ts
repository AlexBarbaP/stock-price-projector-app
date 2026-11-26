import type {
  NothingToSellReason,
  PlanTrigger,
  ProjectedLifetimeResponse,
  SkipReason,
} from "@/api/generated";
import { formatYears } from "@/lib/format";

/** One readable sentence per reason the API gives for a month with no sale. */
export const NOTHING_TO_SELL_TEXT: Record<NothingToSellReason, string> = {
  "no-valuation": "No valuation is available for the ETFs you hold yet.",
  "target-reached": "The yearly target is already reached.",
  "portfolio-underpriced": "The portfolio is underpriced, so selling waits for a better price.",
  "scaled-to-zero": "The multiplier is 0 for the portfolio label, so nothing is planned.",
  "month-covered": "Sales recorded this month already cover its amount.",
  "no-eligible-etf": "No ETF is eligible to sell this month.",
  "below-one-share": "The amount is less than one share of any eligible ETF.",
};

export const SKIP_TEXT: Record<SkipReason, string> = {
  underpriced: "underpriced",
  "no-valuation": "no valuation",
  "no-limit-price": "no limit price",
  "no-shares": "no whole share left",
};

export const TRIGGER_TEXT: Record<PlanTrigger, string> = {
  "sale-recorded": "Sale recorded",
  "transactions-changed": "Transactions changed",
  "target-changed": "Target changed",
  "scaling-changed": "Multipliers changed",
  "valuation-settings-changed": "Valuation settings changed",
  daily: "Daily update",
  "first-view": "Plan calculated",
};

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** Month 1 to 12 as its English short name (D00: English text). */
export const monthName = (month: number) => MONTHS[month - 1] ?? String(month);

/** Whole years of a horizon in months; a part year is dropped, so "50.5+" is never shown. */
export const horizonYears = (horizonMonths: number) => Math.floor(horizonMonths / 12);

/** "50+ years" beyond the horizon, else the API's years to one decimal. */
export function lifetimeText(lifetime: ProjectedLifetimeResponse, horizonMonths: number) {
  return lifetime.beyond_horizon
    ? `${horizonYears(horizonMonths)}+ years`
    : `${formatYears(lifetime.years)} years`;
}
