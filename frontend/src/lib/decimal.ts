/**
 * Reads a number typed the Dutch way and returns it as a dot-decimal string for the API, or null
 * when the text is not a number. Rules:
 * - Spaces around the text are trimmed; a leading "-" is kept (the API decides on ranges).
 * - The comma is the decimal separator ("1,5" -> "1.5").
 * - Dots are thousands separators only in valid groups of three, the first starting 1-9 ("0.125" is a decimal) ("12.000" -> "12000",
 *   "1.234.567,89" -> "1234567.89"); with a comma present, any other dot is refused.
 * - Without a comma, one dot that is not a valid thousands group is a decimal point
 *   ("1.5" -> "1.5", "0.25" -> "0.25"); "1.500" is a thousands group and reads as 1500.
 * - Anything else ("abc", "1.23.4", "1,2,3", "") is refused.
 */
export function parseDecimalInput(text: string): string | null {
  const t = text.trim();
  const negative = t.startsWith("-");
  const body = negative ? t.slice(1) : t;
  const sign = negative ? "-" : "";
  const withDigits = (s: string) => (/\d/.test(s) ? s : null);
  const normalised = (integer: string, fraction: string): string | null => {
    if (integer === "" && fraction === "") return null;
    return `${sign}${integer === "" ? "0" : integer}${fraction === "" ? "" : `.${fraction}`}`;
  };
  const GROUPED = /^[1-9]\d{0,2}(\.\d{3})+$/;
  const PLAIN = /^\d*$/;

  const commas = body.split(",");
  if (commas.length > 2 || withDigits(body) === null) return null;
  if (commas.length === 2) {
    const [integer = "", fraction = ""] = commas;
    if (!PLAIN.test(fraction)) return null;
    if (GROUPED.test(integer)) return normalised(integer.replaceAll(".", ""), fraction);
    return PLAIN.test(integer) ? normalised(integer, fraction) : null;
  }
  if (GROUPED.test(body)) return normalised(body.replaceAll(".", ""), "");
  if (PLAIN.test(body)) return normalised(body, "");
  const dots = body.split(".");
  if (dots.length === 2 && PLAIN.test(dots[0] ?? "") && PLAIN.test(dots[1] ?? "")) {
    return normalised(dots[0] ?? "", dots[1] ?? "");
  }
  return null;
}

/** An API decimal string as the Dutch input shows it: a comma for the decimal point ("61.23" -> "61,23"). */
export const showDecimalInput = (value: string): string => value.replace(".", ",");

/** The sign and the digits of an API decimal string ("-12.50"), without leading or trailing zeros. */
function parts(value: string) {
  const t = value.trim();
  const [integer = "", fraction = ""] = t.replace(/^[-+]/, "").split(".");
  const i = integer.replace(/^0+/, "");
  const f = fraction.replace(/0+$/, "");
  const zero = i === "" && f === "";
  return { negative: t.startsWith("-") && !zero, i, f };
}

/**
 * Orders two API decimal strings exactly, without floats (for sorting money columns): negative
 * when `a` is smaller, positive when larger, 0 when equal.
 */
export function compareDecimal(a: string, b: string): number {
  const x = parts(a);
  const y = parts(b);
  if (x.negative !== y.negative) return x.negative ? -1 : 1;
  const magnitude =
    x.i.length !== y.i.length
      ? x.i.length - y.i.length
      : x.i.localeCompare(y.i) ||
        x.f.padEnd(y.f.length, "0").localeCompare(y.f.padEnd(x.f.length, "0"));
  return x.negative ? -magnitude : magnitude;
}

/**
 * An API decimal string without the zeros the API pads it with, keeping at least `minDecimals`
 * ("200.000000" is "200", "98.4000" with 2 is "98.40"). The digits are the API's; none are added
 * or rounded away.
 */
export function trimDecimal(value: string, minDecimals = 0): string {
  const [integer = "", fraction = ""] = value.trim().split(".");
  let end = fraction.length;
  while (end > minDecimals && fraction[end - 1] === "0") end--;
  const kept = fraction.slice(0, end).padEnd(minDecimals, "0");
  return kept === "" ? integer : `${integer}.${kept}`;
}
