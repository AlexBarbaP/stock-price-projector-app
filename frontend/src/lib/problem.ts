import type { ProblemDetails, ValidationProblem } from "@/api/generated";

const GENERIC = "Something went wrong. Try again.";

/** The problem-details message of a failed call, or `fallback` when it has none. */
export function problemDetailOr(error: unknown, fallback: string): string {
  const detail = (error as { detail?: unknown } | null)?.detail;
  return typeof detail === "string" && detail !== "" ? detail : fallback;
}

/** The problem-details message of a failed call, or a generic one. */
export function problemDetail(error: unknown): string {
  return problemDetailOr(error, GENERIC);
}

/**
 * Splits a problem-details error into per-field messages and a form message. A field is keyed by
 * the last `loc` part, or in "path" mode by the whole `loc` without its "body" prefix, joined with dots.
 */
export function problemMessages(
  error: ProblemDetails | ValidationProblem | null,
  keyBy: "last" | "path" = "last",
): {
  fields: Record<string, string>;
  form?: string;
} {
  if (!error) return { fields: {} };
  if ("errors" in error && Array.isArray(error.errors) && error.errors.length > 0) {
    const fields: Record<string, string> = {};
    for (const e of error.errors) {
      const field =
        keyBy === "last"
          ? String(e.loc[e.loc.length - 1])
          : e.loc.filter((part) => part !== "body").join(".");
      fields[field] ??= e.msg;
    }
    return { fields };
  }
  return { fields: {}, form: problemDetail(error) };
}

/** "label: message" for each field message whose field the form does not show. */
export function strayMessages(
  fields: Record<string, string>,
  shown: ReadonlySet<string>,
  labelOf: (field: string) => string,
): string[] {
  return Object.entries(fields)
    .filter(([field]) => !shown.has(field))
    .map(([field, message]) => (field === "" ? message : `${labelOf(field)}: ${message}`));
}
