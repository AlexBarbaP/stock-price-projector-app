const nonZero = (value: string) => /[1-9]/.test(value);

/** The gain or loss colour of an API decimal string by its sign; none for zero or no value. */
export function signTone(value: string | null): "text-gain" | "text-loss" | undefined {
  if (value === null || !nonZero(value)) return undefined;
  return value.trim().startsWith("-") ? "text-loss" : "text-gain";
}

/** True when an API decimal string is zero ("0.00"), so a table can show a dash instead. */
export const isZero = (value: string) => !nonZero(value);
