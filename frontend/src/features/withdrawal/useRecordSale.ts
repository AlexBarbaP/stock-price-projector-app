import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { recordWithdrawalSale, type SuggestedSaleResponse } from "@/api/generated";
import { invalidateOperations } from "@/features/wallet/ledgerViews";
import type { TransactionBody } from "@/features/wallet/TransactionFormSheet";

/** Today as the date input's value (the owner's local day); the owner corrects it to the fill. */
export function todayInput(): string {
  const d = new Date();
  const two = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`;
}

/** The yearly snapshot is written by an event handler after the sale commits; look again once it had time to run. */
export const SNAPSHOT_FOLLOW_UP_MS = 2000;

/** Record a suggested sale; afterwards the plan (and its history) is fetched again everywhere. */
export function useRecordSale() {
  const queryClient = useQueryClient();
  const [selling, setSelling] = useState<SuggestedSaleResponse | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  function start(sale: SuggestedSaleResponse) {
    setNotice(null);
    setSelling(sale);
  }

  async function submit(body: TransactionBody) {
    if (body.type !== "sell") return;
    const { data } = await recordWithdrawalSale({
      body: {
        symbol_id: body.symbol_id,
        trade_date: body.trade_date,
        quantity: body.quantity,
        price: body.price,
        fees: body.fees,
      },
      throwOnError: true,
    });
    setNotice(
      data.plan_pending
        ? "Sale recorded. The plan will update shortly."
        : "Sale recorded. Plan updated.",
    );
    await invalidateOperations(queryClient, [
      "getWithdrawalPlan",
      "listWithdrawalPlanHistory",
      "listWithdrawalBaseline",
      "getWithdrawalLongevity",
      "listWithdrawalLifetimeSnapshots",
    ]);
    setTimeout(
      () => void invalidateOperations(queryClient, ["listWithdrawalLifetimeSnapshots"]),
      SNAPSHOT_FOLLOW_UP_MS,
    );
  }

  return { selling, notice, start, submit, close: () => setSelling(null) };
}

/** The sell sheet's starting values for a suggested sale. */
export function sheetValues(sale: SuggestedSaleResponse) {
  return {
    type: "sell" as const,
    symbol_id: sale.symbol_id,
    quantity: sale.shares,
    price: sale.limit_price,
    trade_date: todayInput(),
  };
}
