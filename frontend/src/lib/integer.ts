/**
 * Reads a whole number typed in an input (a year, an interval) and returns it, or null when the
 * text is not one. Spaces around the text are trimmed and a leading "-" is kept (the API decides
 * on ranges). Decimals ("1.5", "1,5"), signs other than "-", exponents, inner spaces, empty text
 * and numbers beyond the safe integer range are refused. Same null-on-invalid contract as
 * `parseDecimalInput`.
 */
export function parseIntegerInput(text: string): number | null {
  const t = text.trim();
  if (!/^-?\d+$/.test(t)) return null;
  const value = Number.parseInt(t, 10);
  return Number.isSafeInteger(value) ? value : null;
}

/**
 * Like `parseIntegerInput`, but also reads a signed value as `formatScore` writes it: a leading
 * "+" or the true minus sign (U+2212), so a threshold shown as "+33" or "\u221233" reads back.
 */
export function parseSignedIntegerInput(text: string): number | null {
  const t = text.trim().replace(/^\u2212/, "-");
  return parseIntegerInput(/^\+\d/.test(t) ? t.slice(1) : t);
}
