import type { ProblemDetails, ValidationProblem } from "@/api/generated";

const GENERIC = "Something went wrong. Try again.";

/** The problem-details message of a failed call, or a generic one. */
export function problemDetail(error: unknown): string {
  const detail = (error as { detail?: unknown } | null)?.detail;
  return typeof detail === "string" && detail !== "" ? detail : GENERIC;
}

/** Splits a problem-details error into per-field messages (by the last `loc` part) and a form message. */
export function problemMessages(error: ProblemDetails | ValidationProblem | null): {
  fields: Record<string, string>;
  form?: string;
} {
  if (!error) return { fields: {} };
  if ("errors" in error && error.errors.length > 0) {
    const fields: Record<string, string> = {};
    for (const e of error.errors) {
      const field = String(e.loc[e.loc.length - 1]);
      fields[field] ??= e.msg;
    }
    return { fields };
  }
  return { fields: {}, form: problemDetail(error) };
}
