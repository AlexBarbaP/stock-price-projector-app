import type { ProblemDetails, ValidationProblem } from "@/api/generated";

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
  return { fields: {}, form: error.detail || "Something went wrong. Try again." };
}
