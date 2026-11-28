/**
 * An API decimal string (or a string already cleaned by `parseDecimalInput`) as a plain number for
 * chart series, progress bars and float model inputs. Never use the result to store, sum or
 * compare money.
 */
export const toPlainNumber = (value: string): number => Number(value);
