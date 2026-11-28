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
