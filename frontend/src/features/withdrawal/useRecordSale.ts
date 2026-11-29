import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { recordWithdrawalSale, type SuggestedSaleResponse } from "@/api/generated";
import { invalidateOperations } from "@/features/wallet/ledgerViews";
import type { TransactionBody } from "@/features/wallet/TransactionFormSheet";
import { todayInput } from "@/lib/dateInput";
import { trimDecimal } from "@/lib/decimal";
import type { RecordSaleContext } from "@/features/wallet/TransactionFormSheet";
import { monthLongName } from "./text";

/** Record a suggested sale; afterwards the plan (and its history) is fetched again everywhere. */
export function useRecordSale({
  onRecorded,
}: {
  /** Called once the sale is saved (the page's confirmation); `pending` is true while the plan is still being recalculated. */
  onRecorded?: (sale: { symbol_id: string; shares: string }, pending: boolean) => void;
} = {}) {
  const queryClient = useQueryClient();
  const [selling, setSelling] = useState<{ sale: SuggestedSaleResponse; month: number } | null>(
    null,
  );
  function start(sale: SuggestedSaleResponse, planMonth: number) {
    setSelling({ sale, month: planMonth });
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
    onRecorded?.(
      { symbol_id: body.symbol_id, shares: String(body.quantity) },
      data.plan_pending === true,
    );
    await invalidateOperations(queryClient, [
      "getWithdrawalPlan",
      "listWithdrawalPlanHistory",
      "listWithdrawalBaseline",
      "getWithdrawalLongevity",
      "listHoldings",
    ]);
  }

  const sheet = selling && {
    initialValues: sheetValues(selling.sale),
    recordSale: recordSaleOf(selling.sale, selling.month),
  };

  return { sheet, start, submit, close: () => setSelling(null) };
}

/** The sell sheet's starting values for a suggested sale: the API's numbers without their padding. */
export function sheetValues(sale: SuggestedSaleResponse) {
  return {
    type: "sell" as const,
    symbol_id: sale.symbol_id,
    quantity: trimDecimal(sale.shares),
    price: trimDecimal(sale.limit_price, 2),
    fees: "0.00",
    trade_date: todayInput(),
  };
}

/** What the Record sale sheet shows about the plan: its month and the sale as suggested. */
export function recordSaleOf(sale: SuggestedSaleResponse, month: number): RecordSaleContext {
  return {
    month: monthLongName(month),
    suggestion: { shares: sale.shares, limit_price: sale.limit_price, amount: sale.amount },
  };
}
