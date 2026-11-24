/** D00 decision 1: English text, Dutch number and date formatting, Amsterdam time. */
const LOCALE = "nl-NL";
const TIME_ZONE = "Europe/Amsterdam";

const euro = new Intl.NumberFormat(LOCALE, {
  style: "currency",
  currency: "EUR",
  minimumFractionDigits: 2,
  maximumFractionDigits: 4,
});

/** Display only: the API sends the price as a decimal string in euro ("€ 1.234,56"). */
export const formatPrice = (price: string) => euro.format(Number(price));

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
