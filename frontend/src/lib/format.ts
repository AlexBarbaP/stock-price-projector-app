/** D00 decision 1: English text, Dutch number and date formatting, Amsterdam time. */
const LOCALE = "nl-NL";
const TIME_ZONE = "Europe/Amsterdam";

const MINUS = "\u2212";
/** D00: a negative number shows the true minus sign (U+2212), not the ASCII hyphen. */
const minus = (text: string) => text.replace(/-/g, MINUS);
/** True when the formatted magnitude still shows a non-zero digit (so a rounded-away amount has no sign). */
const isNonZero = (text: string) => /[1-9]/.test(text);

/** ADR 0004: ROUND_HALF_EVEN at display, so a half rounds to the even digit like the API. */
const ROUNDING = { roundingMode: "halfEven" } as const;

const numberFormats = new Map<string, Intl.NumberFormat>();
const numberFormat = (min: number, max = min) => {
  const key = `${min}-${max}`;
  let format = numberFormats.get(key);
  if (!format) {
    format = new Intl.NumberFormat(LOCALE, {
      minimumFractionDigits: min,
      maximumFractionDigits: max,
      ...ROUNDING,
    });
    numberFormats.set(key, format);
  }
  return format;
};

type Sign = "negative" | "always";

/** A sign (U+2212 for a negative number, "+" when asked) in front of the currency, then the magnitude. */
function withCurrency(value: string, currency: string, sign: Sign, min: number, max: number) {
  const n = Number(value);
  const magnitude = numberFormat(min, max).format(Math.abs(n));
  const symbol = currency === "EUR" ? "\u20ac" : currency;
  let prefix = "";
  if (isNonZero(magnitude)) {
    if (n < 0) prefix = MINUS;
    else if (sign === "always") prefix = "+";
  }
  return `${prefix}${symbol}\u00a0${magnitude}`;
}

/** Display only: a price (decimal string) with 2 dp, up to 4 when it has them ("€ 98,40", "€ 61,2051"; ADR 0004). */
export const formatPrice = (price: string, currency = "EUR") =>
  withCurrency(price, currency, "negative", 2, 4);

/** Display only: a money amount (decimal string) with 2 dp, "€ 1.234,56"; "−€ 412,00" when negative (ADR 0004). */
export const formatMoney = (amount: string, currency = "EUR") =>
  withCurrency(amount, currency, "negative", 2, 2);

/** Display only: a money amount for a field with a "€" prefix, "24.000,00" (2 dp, no symbol). */
export const formatAmount = (amount: string) => minus(numberFormat(2).format(Number(amount)));

/** Display only: a gain or loss with its sign before the currency, "+€ 412,00" / "−€ 87,15" (never colour alone). */
export const formatSignedMoney = (amount: string, currency = "EUR") =>
  withCurrency(amount, currency, "always", 2, 2);

/** Display only: a whole-euro amount for chart axes, "€ 12.000"; "−€ 1.500" when negative. */
export const formatMoneyWhole = (amount: string, currency = "EUR") =>
  withCurrency(amount, currency, "negative", 0, 0);

/** Display only: a chart tick in thousands for a wide range, "€ 200k", "€ 1.500k" ("€ 750" below 1.000). */
export function formatMoneyCompact(amount: string, currency = "EUR"): string {
  const n = Number(amount);
  if (Math.abs(n) < 1000) return withCurrency(amount, currency, "negative", 0, 0);
  const thousands = numberFormat(0).format(Math.abs(n) / 1000);
  const symbol = currency === "EUR" ? "\u20ac" : currency;
  return `${n < 0 ? MINUS : ""}${symbol}\u00a0${thousands}k`;
}

const shares = new Intl.NumberFormat(LOCALE, {
  minimumFractionDigits: 0,
  maximumFractionDigits: 6,
  roundingMode: "halfEven",
});

/** Display only: a whole count with Dutch thousands separators, "10.000". */
export const formatInteger = (value: number) => numberFormat(0).format(value);

/**
 * Display only: a plain number for a form field (a weight, a model parameter), "10.000", "1,0":
 * at least `minDecimals`, up to 6 so a stored value is never rounded away.
 */
export const formatNumber = (value: number, minDecimals = 0) =>
  minus(numberFormat(minDecimals, Math.max(minDecimals, 6)).format(value));

/** Display only: a file's size, "512 B", "54 KB", "1,5 MB" (the import's detected file). */
export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${numberFormat(0).format(bytes)}\u00a0B`;
  if (bytes < 1024 * 1024) return `${numberFormat(0).format(Math.round(bytes / 1024))}\u00a0KB`;
  return `${numberFormat(0, 1).format(bytes / (1024 * 1024))}\u00a0MB`;
}

/** Display only: a share quantity (decimal string), up to 6 dp without trailing zeros. */
export const formatShares = (quantity: string) => shares.format(Number(quantity));

/** A percentage the API already worked out, "22.89" as "22,9%" (1 dp; pass 2 for tax rates). */
export const formatPercent = (value: string, decimals = 1) => {
  const text = numberFormat(decimals).format(Number(value));
  return `${isNonZero(text) ? minus(text) : text.replace(/-/g, "")}%`;
};

/** A percentage with its sign: "1.83" as "+1,8%", "-0.4" as "\u22120,4%", zero without a sign. */
export const formatSignedPercent = (value: string, decimals = 1) => {
  const text = numberFormat(decimals).format(Math.abs(Number(value)));
  if (!isNonZero(text)) return `${text}%`;
  return `${Number(value) < 0 ? MINUS : "+"}${text}%`;
};

const dateFormat = new Intl.DateTimeFormat(LOCALE, {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: TIME_ZONE,
});
const shortDateFormat = new Intl.DateTimeFormat(LOCALE, {
  day: "numeric",
  month: "short",
  timeZone: TIME_ZONE,
});
const monthFormat = new Intl.DateTimeFormat(LOCALE, {
  month: "short",
  year: "numeric",
  timeZone: TIME_ZONE,
});

/** Noon UTC is the same calendar day in Amsterdam all year, so a calendar date is not shifted. */
const calendarDate = (isoDate: string) => {
  const [year, month, day] = isoDate.split("-").map(Number);
  return new Date(Date.UTC(year, month - 1, day, 12));
};

const monthNameFormat = new Intl.DateTimeFormat(LOCALE, { month: "short", timeZone: TIME_ZONE });

/** The month of an ISO calendar date alone, "dec", "mrt" (chart axis ticks between years). */
export const formatMonthName = (isoDate: string) =>
  monthNameFormat.format(calendarDate(isoDate)).replace(".", "");

/** An ISO calendar date ("2026-11-21") as "21 nov 2026"; not shifted by any time zone. */
export const formatDate = (isoDate: string) => dateFormat.format(calendarDate(isoDate));

/** An ISO calendar date as day and month, "21 nov". */
export const formatShortDate = (isoDate: string) => shortDateFormat.format(calendarDate(isoDate));

/** An ISO calendar date as month and year, "dec 2026". */
export const formatMonth = (isoDate: string) => monthFormat.format(calendarDate(isoDate));

/** The Amsterdam calendar date of an ISO 8601 instant ("2026-11-24T23:30:00Z" is "25 nov 2026"). */
export const formatInstantDate = (iso: string) => dateFormat.format(new Date(iso));

/** The Amsterdam day and month of an ISO 8601 instant, "20 nov" (stale data age). */
export const formatInstantShortDate = (iso: string) => shortDateFormat.format(new Date(iso));

const dateTimeParts = new Intl.DateTimeFormat(LOCALE, {
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
  timeZone: TIME_ZONE,
});

function dateTimeText(iso: string, withYear: boolean) {
  const part = Object.fromEntries(
    dateTimeParts.formatToParts(new Date(iso)).map((p) => [p.type, p.value]),
  );
  const day = `${part.day} ${part.month}${withYear ? ` ${part.year}` : ""}`;
  return `${day}, ${part.hour}:${part.minute}`;
}

/** An ISO 8601 instant as Amsterdam day, month and time without the year, "21 nov, 18:35" (data age). */
export const formatDateTime = (iso: string) => dateTimeText(iso, false);

/** An ISO 8601 instant as Amsterdam date and time with the year, "21 nov 2026, 18:35". */
export const formatDateTimeWithYear = (iso: string) => dateTimeText(iso, true);

const MINUTE = 60_000;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

const dayParts = new Intl.DateTimeFormat("en-US", {
  year: "numeric",
  month: "numeric",
  day: "numeric",
  timeZone: TIME_ZONE,
});

/** The Amsterdam calendar day as a day number, independent of the machine time zone. */
function amsterdamDay(date: Date): number {
  const part = Object.fromEntries(dayParts.formatToParts(date).map((p) => [p.type, p.value]));
  return Date.UTC(Number(part.year), Number(part.month) - 1, Number(part.day)) / DAY;
}

/** A past instant as the designs write it: "just now", "10 min ago", "2 h ago", "Yesterday", "3 days ago", "2 weeks ago". */
export function formatRelative(iso: string, now: Date = new Date()): string {
  const then = new Date(iso);
  const elapsed = now.getTime() - then.getTime();
  if (elapsed < MINUTE) return "just now";
  if (elapsed < HOUR) return `${Math.floor(elapsed / MINUTE)} min ago`;
  if (elapsed < DAY) return `${Math.floor(elapsed / HOUR)} h ago`;
  const days = amsterdamDay(now) - amsterdamDay(then);
  if (days <= 1) return "Yesterday";
  if (days < 7) return `${days} days ago`;
  const weeks = Math.floor(days / 7);
  if (weeks < 5) return weeks === 1 ? "1 week ago" : `${weeks} weeks ago`;
  return formatInstantDate(iso);
}

/** Presentation only: moves the decimal point on the text, so no float rounding. */
export function shift(value: string, places: number): string {
  const trimmed = value.trim();
  if (trimmed.startsWith("-")) return `-${shift(trimmed.slice(1), places)}`;
  if (!/^\d*\.?\d*$/.test(trimmed) || trimmed === "" || trimmed === ".") return trimmed;
  const [whole = "", fraction = ""] = trimmed.split(".");
  let digits: string;
  let point: number;
  if (places > 0) {
    digits = whole + fraction.padEnd(places, "0");
    point = whole.length + places;
  } else {
    digits = whole.padStart(-places + 1, "0") + fraction;
    point = Math.max(whole.length, -places + 1) + places;
  }
  const intPart = digits.slice(0, point).replace(/^0+(?=\d)/, "") || "0";
  const fracPart = digits.slice(point).replace(/0+$/, "");
  return fracPart ? `${intPart}.${fracPart}` : intPart;
}

/** A fraction as plain percentage text ("0.0604" is "6.04"), exact. */
export const toPercent = (fraction: string) => shift(fraction, 2);

/** Display only: a fraction the API sent ("0.060450") shown exactly as a percentage ("6,045%"). */
export const formatFraction = (value: string) => `${minus(toPercent(value)).replace(".", ",")}%`;

const ratioFormats = new Map<string, Intl.NumberFormat>();
const ratioFormat = (signDisplay: "negative" | "exceptZero", decimals: number) => {
  const key = `${signDisplay}-${decimals}`;
  let format = ratioFormats.get(key);
  if (!format) {
    format = new Intl.NumberFormat(LOCALE, {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
      signDisplay,
      roundingMode: "halfEven",
    });
    ratioFormats.set(key, format);
  }
  return format;
};

/** A ratio ("0.6667") as percentage text ("66,7%"): shifted on the text, no float. */
const ratioText = (value: string, format: Intl.NumberFormat) => {
  const trimmed = value.trim();
  const magnitude = Number(shift(trimmed.replace(/^[-+]/, ""), 2));
  return `${minus(format.format(trimmed.startsWith("-") ? -magnitude : magnitude))}%`;
};

/** Display only: a ratio the API sent ("0.6667") as a percentage, one decimal by default ("66,7%"; 0 gives "67%"). */
export const formatRatio = (value: string, decimals = 1) =>
  ratioText(value, ratioFormat("negative", decimals));

/** Display only: a signed ratio ("-0.0280") as a signed percentage ("−2,8%"; 2 decimals give "+6,60%"). */
export const formatSignedRatio = (value: string, decimals = 1) =>
  ratioText(value, ratioFormat("exceptZero", decimals));

/** Display only: a withdrawal multiplier the API sent ("1.5") with two decimals, "1,50" (glossary: Valuation scaling). */
export const formatMultiplier = (value: string) => numberFormat(2).format(Number(value));

/** Display only: a fraction ("0.36") as a rate with at least two decimals, "36,00%"; extra digits are kept ("6,045%"). */
export const formatRate = (value: string) => {
  const [whole = "0", fraction = ""] = minus(toPercent(value)).split(".");
  return `${whole},${fraction.padEnd(2, "0")}%`;
};

const yearsFormat = new Intl.NumberFormat(LOCALE, {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
  roundingMode: "halfEven",
});

/** Display only: years the API already worked out to 1 decimal ("12.3" becomes "12,3"). */
export const formatYears = (years: string) => yearsFormat.format(Number(years));

/** Display only: the API's years as a whole number for a sentence ("19.3" is "19"). */
export const formatWholeYears = (years: string) => numberFormat(0).format(Number(years));

/** The year of an ISO calendar date, "2006". */
export const formatYearOf = (isoDate: string) => isoDate.slice(0, 4);

/** Display only: a valuation score (-100..+100) with its sign, "+47", "\u221212", "0". */
export const formatScore = (score: number) => {
  if (score > 0) return `+${score}`;
  return minus(String(score));
};
