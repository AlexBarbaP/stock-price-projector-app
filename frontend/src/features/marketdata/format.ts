/**
 * The venue by name and code (spec 14 decision 25): "XETRA (XETR)". When the API sends the code as
 * the name (a venue it does not know), the code is not repeated.
 */
export const exchangeText = (name: string, code: string) =>
  name === code ? name : `${name} (${code})`;
