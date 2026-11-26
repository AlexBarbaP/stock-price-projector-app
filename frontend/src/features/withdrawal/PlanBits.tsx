import { ADVICE_NOTICE } from "@/features/valuation/labels";

/** Where the yearly target is set. */
export const SETTINGS_LINK = { to: "/settings", search: { section: "withdrawal" } } as const;

/** The F35 notice shown wherever the plan or its targets appear. */
export function Advice({ className = "" }: { className?: string }) {
  return <p className={`text-sm text-muted-foreground ${className}`}>{ADVICE_NOTICE}</p>;
}
