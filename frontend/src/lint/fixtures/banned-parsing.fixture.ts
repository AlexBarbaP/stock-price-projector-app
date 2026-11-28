// Deliberately bad code: src/lint/numberParsingBan.test.ts lints this text as if it lived in
// src/features/ and expects one report per banned form. Excluded from the normal lint run.
declare const text: string;
declare const input: { value: string };
declare const e: { target: { value: string } };
declare function toPlainNumber(value: string): number;

export const viaParseFloat = parseFloat(text);
export const viaNumberParseFloat = Number.parseFloat(text);
export const viaComma = text.replace(",", ".");
export const viaCommaAll = text.replaceAll(",", ".");
export const viaNumber = Number(text);
export const viaGlobalThisNumber = globalThis.Number(text);
export const viaWindowNumber = window.Number(text);
export const viaWindowParseFloat = window.parseFloat(text);
export const viaGlobalThisParseFloat = globalThis.parseFloat(text);
export const viaRegexComma = text.replace(/,/g, ".");
export const viaRegexCommaAll = text.replaceAll(/,/g, ".");
export const viaNewNumber = new Number(text);
export const viaPlainNumberOnInput = toPlainNumber(input.value);
export const viaPlainNumberOnEvent = toPlainNumber(e.target.value);
