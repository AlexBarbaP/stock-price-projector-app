import type { NothingToSellReason } from "@/api/generated";
import { NOTHING_TO_SELL_TEXT } from "./text";

/** Where the yearly target is set. */
export const SETTINGS_LINK = { to: "/settings", search: { section: "withdrawal" } } as const;

/** Why a month has no sale, in one sentence (the Dashboard plan tile). */
export function NothingToSell({ reason }: { reason: NothingToSellReason }) {
  return (
    <div>
      <p className="font-medium">Nothing to sell this month</p>
      <p className="text-muted-foreground">{NOTHING_TO_SELL_TEXT[reason]}</p>
    </div>
  );
}
