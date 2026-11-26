import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useEffect } from "react";
import { getWithdrawalPlanOptions } from "@/api/generated/@tanstack/react-query.gen";
import { Button } from "@/components/ui/button";
import type { TileProps } from "@/features/dashboard/tiles";
import { ADVICE_NOTICE } from "@/features/valuation/labels";
import { TransactionFormSheet } from "@/features/wallet/TransactionFormSheet";
import { useAllSymbols } from "@/features/wallet/useAllSymbols";
import { formatMoney, formatPrice, formatShares } from "@/lib/format";
import { NOTHING_TO_SELL_TEXT } from "./text";
import { todayInput, useRecordSale } from "./useRecordSale";

const TARGET_LINK = { to: "/settings", search: { section: "withdrawal" } } as const;

function SetTarget() {
  return (
    <p className="text-sm">
      <Link
        {...TARGET_LINK}
        className="font-medium text-primary underline-offset-4 hover:underline"
      >
        Set your yearly target
      </Link>{" "}
      to get a plan.
    </p>
  );
}

const Advice = () => <p className="text-xs text-muted-foreground">{ADVICE_NOTICE}</p>;

/** Both tiles read the same query, so one request serves them. */
function usePlan(onHasData: TileProps["onHasData"]) {
  const { data: plan } = useSuspenseQuery(getWithdrawalPlanOptions());
  const hasData = plan.status === "ok";
  useEffect(() => onHasData(hasData), [onHasData, hasData]);
  return plan;
}

/** D02: this month's suggested amount and sales, with Record sale one click away. */
export function MonthPlanTile({ onHasData }: TileProps) {
  const plan = usePlan(onHasData);
  const symbols = useAllSymbols();
  const recording = useRecordSale();
  const name = (id: string) => symbols.find((s) => s.id === id)?.name ?? id;
  const month = plan.months?.find((m) => m.kind === "current");
  const selling = recording.selling;

  return (
    <section aria-label="This month's plan" className="flex flex-col gap-3 text-sm">
      {plan.status === "no-target" || !month ? (
        <SetTarget />
      ) : (
        <>
          <p className="text-xl font-semibold tabular-nums">
            {month.amount !== null ? formatMoney(month.amount) : "—"}
          </p>
          <p className="text-muted-foreground tabular-nums">
            Withdrawn {formatMoney(month.withdrawn)}
            {month.still_to_sell !== null && `, still to sell ${formatMoney(month.still_to_sell)}`}
          </p>
          {recording.notice && <p role="status">{recording.notice}</p>}
          <ul className="flex flex-col gap-2">
            {month.sales.map((sale) => (
              <li key={sale.symbol_id} className="flex items-center justify-between gap-3">
                <span>
                  <span className="font-medium">{name(sale.symbol_id)}</span>{" "}
                  <span className="tabular-nums">
                    {formatShares(sale.shares)} shares, limit {formatPrice(sale.limit_price)}
                  </span>
                </span>
                <Button
                  variant="outline"
                  aria-label={`Record sale of ${name(sale.symbol_id)}`}
                  onClick={() => recording.start(sale)}
                >
                  Record sale
                </Button>
              </li>
            ))}
          </ul>
          {month.nothing_to_sell && (
            <div>
              <p className="font-medium">Nothing to sell this month</p>
              <p className="text-muted-foreground">{NOTHING_TO_SELL_TEXT[month.nothing_to_sell]}</p>
            </div>
          )}
        </>
      )}
      <Advice />
      {selling && (
        <TransactionFormSheet
          mode="add"
          lockedType="sell"
          initialValues={{
            type: "sell",
            symbol_id: selling.symbol_id,
            quantity: selling.shares,
            price: selling.limit_price,
            trade_date: todayInput(),
          }}
          onSubmit={recording.submit}
          onClose={recording.close}
        />
      )}
    </section>
  );
}

/** D02: withdrawn against the yearly target; the bar uses the API's `progress`, nothing worked out here. */
export function YearlyProgressTile({ onHasData }: TileProps) {
  const plan = usePlan(onHasData);
  const s = plan.summary;
  return (
    <section aria-label="Yearly progress" className="flex flex-col gap-3 text-sm">
      {plan.status === "no-target" || !s ? (
        <SetTarget />
      ) : (
        <>
          <p className="text-xl font-semibold tabular-nums">
            {formatMoney(s.withdrawn_so_far)} of {formatMoney(s.target)}
          </p>
          {s.progress !== null && (
            <progress
              aria-label="Progress towards the yearly target"
              className="h-2 w-full"
              max={1}
              value={Number(s.progress)}
            />
          )}
          <p className="text-muted-foreground">
            Projected year-end{" "}
            <span className="tabular-nums text-foreground">
              {formatMoney(s.projected_year_end)}
            </span>
          </p>
        </>
      )}
      <Advice />
    </section>
  );
}
