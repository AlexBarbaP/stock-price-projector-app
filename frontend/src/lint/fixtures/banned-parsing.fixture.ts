// Deliberately bad code: src/lint/numberParsingBan.test.ts lints this text as if it lived in
// src/features/ and expects one report per banned form. Excluded from the normal lint run.
declare const text: string;

export const viaParseFloat = parseFloat(text);
export const viaNumberParseFloat = Number.parseFloat(text);
export const viaComma = text.replace(",", ".");
export const viaCommaAll = text.replaceAll(",", ".");
export const viaNumber = Number(text);
