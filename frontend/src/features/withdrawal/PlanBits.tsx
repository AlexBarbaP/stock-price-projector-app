import { type ReactNode } from "react";
import type { NothingToSellReason, SuggestedSaleResponse } from "@/api/generated";
import { Button } from "@/components/ui/button";
import { ADVICE_NOTICE } from "@/features/valuation/labels";
import { formatMoney, formatPrice, formatShares } from "@/lib/format";
import { NOTHING_TO_SELL_TEXT } from "./text";

/** Where the yearly target is set. */
export const SETTINGS_LINK = { to: "/settings", search: { section: "withdrawal" } } as const;

/** The F35 notice shown wherever the plan or its targets appear. */
export function AdviceNotice({ className = "" }: { className?: string }) {
  return <p className={`text-sm text-muted-foreground ${className}`}>{ADVICE_NOTICE}</p>;
}

/** "Withdrawn X of Y", the one wording for the yearly progress on the plan page and the tile. */
export function WithdrawnOfTarget({
  withdrawn,
  target,
  suffix,
}: {
  withdrawn: string;
  target: string;
  suffix?: ReactNode;
}) {
  return (
    <>
      Withdrawn {formatMoney(withdrawn)} of {formatMoney(target)}
      {suffix}
    </>
  );
}

/** One suggested sale: the ETF, shares, limit price and proceeds, with Record sale. */
export function SaleLine({
  sale,
  name,
  onRecord,
}: {
  sale: SuggestedSaleResponse;
  name: string;
  onRecord: (sale: SuggestedSaleResponse) => void;
}) {
  return (
    <div className="flex items-center justify-between gap-3">
      <span>
        <span className="font-medium">{name}</span>{" "}
        <span className="tabular-nums">
          {formatShares(sale.shares)} shares, limit {formatPrice(sale.limit_price)} (≈{" "}
          {formatMoney(sale.amount)})
        </span>
      </span>
      <Button aria-label={`Record sale of ${name}`} onClick={() => onRecord(sale)}>
        Record sale
      </Button>
    </div>
  );
}

/** Why a month has no sale, in one sentence. */
export function NothingToSell({ reason }: { reason: NothingToSellReason }) {
  return (
    <div>
      <p className="font-medium">Nothing to sell this month</p>
      <p className="text-muted-foreground">{NOTHING_TO_SELL_TEXT[reason]}</p>
    </div>
  );
}
