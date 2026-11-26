/** D00 decision 1: English text, Dutch number and date formatting, Amsterdam time. */
const LOCALE = "nl-NL";
const TIME_ZONE = "Europe/Amsterdam";

const euro = new Intl.NumberFormat(LOCALE, {
  style: "currency",
  currency: "EUR",
  minimumFractionDigits: 2,
  maximumFractionDigits: 4,
  roundingMode: "halfEven",
});

/** D00: a negative number shows the true minus sign (U+2212), not the ASCII hyphen. */
const minus = (text: string) => text.replace(/-/g, "\u2212");

/** Display only: the API sends the price as a decimal string in euro ("€ 1.234,56"). */
export const formatPrice = (price: string) => minus(euro.format(Number(price)));

/** ADR 0004: ROUND_HALF_EVEN at display, so a half rounds to the even digit like the API. */
const ROUNDING = { roundingMode: "halfEven" } as const;

const moneyFormats = new Map<string, Intl.NumberFormat>();
const money = (currency: string) => {
  let format = moneyFormats.get(currency);
  if (!format) {
    format = new Intl.NumberFormat(LOCALE, {
      style: "currency",
      currency,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
      ...ROUNDING,
    });
    moneyFormats.set(currency, format);
  }
  return format;
};

/** Display only: a money amount (decimal string) with 2 dp, "€ 1.234,56" (ADR 0004). */
export const formatMoney = (amount: string, currency = "EUR") =>
  minus(money(currency).format(Number(amount)));

const signedMoneyFormats = new Map<string, Intl.NumberFormat>();
const signedMoney = (currency: string) => {
  let format = signedMoneyFormats.get(currency);
  if (!format) {
    format = new Intl.NumberFormat(LOCALE, {
      style: "currency",
      currency,
      minimumFractionDigits: 2,
      maximumFractionDigits: 2,
      signDisplay: "exceptZero",
      ...ROUNDING,
    });
    signedMoneyFormats.set(currency, format);
  }
  return format;
};

/** Display only: a gain or loss with its sign, "€ +900,00" (D00: never colour alone). */
export const formatSignedMoney = (amount: string, currency = "EUR") =>
  minus(signedMoney(currency).format(Number(amount)));

const shares = new Intl.NumberFormat(LOCALE, {
  minimumFractionDigits: 0,
  maximumFractionDigits: 6,
  roundingMode: "halfEven",
});

/** Display only: a share quantity (decimal string), up to 6 dp without trailing zeros. */
export const formatShares = (quantity: string) => shares.format(Number(quantity));

const percent = new Intl.NumberFormat(LOCALE, {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
  roundingMode: "halfEven",
});

/** Display only: a percentage the API already worked out ("22.89" becomes "22,89%"). */
export const formatPercent = (value: string) => `${minus(percent.format(Number(value)))}%`;

const signedPercent = new Intl.NumberFormat(LOCALE, {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
  signDisplay: "exceptZero",
  roundingMode: "halfEven",
});

/** Display only: a percentage with its sign ("17.31" becomes "+17,31%"). */
export const formatSignedPercent = (value: string) =>
  `${minus(signedPercent.format(Number(value)))}%`;

const date = new Intl.DateTimeFormat(LOCALE, {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: TIME_ZONE,
});

/** An ISO calendar date ("2026-11-21") as "21 nov 2026"; not shifted by any time zone. */
export const formatDate = (isoDate: string) => {
  const [year, month, day] = isoDate.split("-").map(Number);
  // Noon UTC is the same calendar day in Amsterdam all year.
  return date.format(new Date(Date.UTC(year, month - 1, day, 12)));
};

/** The Amsterdam calendar date of an ISO 8601 instant ("2026-11-24T23:30:00Z" is "25 nov 2026"). */
export const formatInstantDate = (iso: string) => date.format(new Date(iso));

const dateTime = new Intl.DateTimeFormat(LOCALE, {
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  timeZone: TIME_ZONE,
});

/** An ISO 8601 instant as Amsterdam date and time ("21 nov 2026, 18:35"). */
export const formatDateTime = (iso: string) => dateTime.format(new Date(iso));

/** Presentation only: moves the decimal point on the text, so no float rounding. */
export function shift(value: string, places: number): string {
  const trimmed = value.trim();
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
export const formatFraction = (value: string) => `${toPercent(value).replace(".", ",")}%`;

const ratioFormat = (signDisplay: "negative" | "exceptZero") =>
  new Intl.NumberFormat(LOCALE, {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
    signDisplay,
    roundingMode: "halfEven",
  });
const ratioPercent = ratioFormat("negative");
const signedRatioPercent = ratioFormat("exceptZero");

/** A ratio ("0.6667") as one-decimal percentage text ("66,7%"): shifted on the text, no float. */
const ratioText = (value: string, format: Intl.NumberFormat) => {
  const trimmed = value.trim();
  const magnitude = Number(shift(trimmed.replace(/^[-+]/, ""), 2));
  return `${minus(format.format(trimmed.startsWith("-") ? -magnitude : magnitude))}%`;
};

/** Display only: a ratio the API sent ("0.6667") as a percentage with one decimal ("66,7%"). */
export const formatRatio = (value: string) => ratioText(value, ratioPercent);

/** Display only: a signed ratio ("-0.0280") as a signed percentage ("−2,8%"). */
export const formatSignedRatio = (value: string) => ratioText(value, signedRatioPercent);

const multiplier = new Intl.NumberFormat(LOCALE, {
  minimumFractionDigits: 0,
  maximumFractionDigits: 2,
  roundingMode: "halfEven",
});

/** Display only: a withdrawal multiplier the API sent ("1.50") as "×1,5". */
export const formatMultiplier = (value: string) => `×${multiplier.format(Number(value))}`;

const yearsFormat = new Intl.NumberFormat(LOCALE, {
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
  roundingMode: "halfEven",
});

/** Display only: years the API already worked out to 1 decimal ("12.3" becomes "12,3"). */
export const formatYears = (years: string) => yearsFormat.format(Number(years));
