import type {
  NothingToSellReason,
  RecordedSaleResponse,
  PlanTrigger,
  ProjectedLifetimeResponse,
  SkipReason,
} from "@/api/generated";
import { formatMonthName, formatShortDate, formatWholeYears } from "@/lib/format";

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

/** The month table's clause after "Nothing to sell this month —" (D09 Plan-nothing-to-sell). */
export const NOTHING_TO_SELL_CLAUSE: Record<NothingToSellReason, string> = {
  "no-valuation": "no valuation is available for the ETFs you hold yet.",
  "target-reached": "the yearly target is already reached.",
  "portfolio-underpriced": "every ETF is underpriced.",
  "scaled-to-zero": "the multiplier is 0 for the portfolio label.",
  "month-covered": "sales recorded this month already cover its amount.",
  "no-eligible-etf": "no ETF is eligible to sell.",
  "below-one-share": "the amount is less than one share of any eligible ETF.",
};

export const SKIP_TEXT: Record<SkipReason, string> = {
  underpriced: "underpriced",
  "no-valuation": "no valuation",
  "no-limit-price": "no limit price",
  "no-shares": "no whole share left",
};

/** D09 history wording per trigger ("Prices updated", "Yearly target changed", ...). */
export const TRIGGER_TEXT: Record<PlanTrigger, string> = {
  "sale-recorded": "Sale recorded",
  "transactions-changed": "Transactions changed",
  "target-changed": "Yearly target changed",
  "scaling-changed": "Valuation scaling changed",
  "valuation-settings-changed": "Valuation settings changed",
  daily: "Prices updated",
  "first-view": "Plan calculated",
};

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** Month 1 to 12 as its English short name (D00: English text). */
export const monthName = (month: number) => MONTHS[month - 1] ?? String(month);

/** "Jan–Nov", or "Nov" alone when the range is one month. */
export const monthSpan = (first: number, last: number) =>
  first === last ? monthName(first) : `${monthName(first)}–${monthName(last)}`;

const LONG_MONTHS = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

/** Month 1 to 12 as its English full name, "November" (D09: "Why November's amount"). */
export const monthLongName = (month: number) => LONG_MONTHS[month - 1] ?? String(month);

const TWO_DIGIT_MONTHS = LONG_MONTHS.map((_, i) => String(i + 1).padStart(2, "0"));

/** The month of an API "YYYY-MM" as its English full name; a month that is not 01 to 12 throws. */
export function isoMonthLongName(isoMonth: string): string {
  const match = /^\d{4}-(\d{2})$/.exec(isoMonth);
  const index = match ? TWO_DIGIT_MONTHS.indexOf(match[1]) : -1;
  if (index < 0) throw new Error(`Not a year-month: ${isoMonth}`);
  return LONG_MONTHS[index];
}

/** The plan's open months in the design's words: "dec", "nov + dec", "mar – dec". */
export function openMonthsText(months: number[]): string {
  const names = months.map((m) => monthName(m).toLowerCase());
  if (names.length <= 2) return names.join(" + ");
  return `${names[0]} – ${names[names.length - 1]}`;
}

/** Whole years of a horizon in months; a part year is dropped, so "50.5+" is never shown. */
export const horizonYears = (horizonMonths: number) => Math.floor(horizonMonths / 12);

/** "19 years" (whole years, as a sentence says it); "50+ years" beyond the horizon. */
export function wholeLifetimeText(lifetime: ProjectedLifetimeResponse, horizonMonths: number) {
  return lifetime.beyond_horizon
    ? `${horizonYears(horizonMonths)}+ years`
    : `${formatWholeYears(lifetime.years)} years`;
}

/** The days of a month's recorded sales: "on 3 nov", "(3 and 21 nov)"; "" with none. */
export function recordedDaysText(recorded: RecordedSaleResponse[]): string {
  if (recorded.length === 0) return "";
  const dates = [...new Set(recorded.map((r) => r.trade_date))];
  if (dates.length === 1) return `on ${formatShortDate(dates[0])}`;
  const days = dates.map((d) => formatShortDate(d).split(" ")[0]);
  const last = days.pop();
  return `(${days.join(", ")} and ${last} ${formatMonthName(dates[0])})`;
}

/** The baseline year still in progress is the plan year, whichever month it has reached. */
export const isYearInProgress = (year: number, planYear: number) => year === planYear;
