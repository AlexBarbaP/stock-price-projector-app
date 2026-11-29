import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import {
  listWithdrawalLifetimeSnapshots,
  recordWithdrawalSale,
  type SuggestedSaleResponse,
} from "@/api/generated";
import { invalidateOperations } from "@/features/wallet/ledgerViews";
import type { TransactionBody } from "@/features/wallet/TransactionFormSheet";
import { todayInput } from "@/lib/dateInput";
import { trimDecimal } from "@/lib/decimal";
import type { RecordSaleContext } from "@/features/wallet/TransactionFormSheet";
import { monthLongName } from "./text";

/** The yearly snapshot is written by an event handler after the sale commits; look again about once a second. */
export const SNAPSHOT_POLL_MS = 1000;
/** Give up waiting for the new snapshot after this long. */
export const SNAPSHOT_POLL_MAX_MS = 10_000;

/** The newest snapshot's identity (year and computation time), or null when there is none. */
async function newestSnapshot(): Promise<string | null> {
  const { data } = await listWithdrawalLifetimeSnapshots({ throwOnError: true });
  const newest = data.items[0];
  return newest ? `${newest.year}|${newest.computed_at}` : null;
}

/** Record a suggested sale; afterwards the plan (and its history) is fetched again everywhere. */
export function useRecordSale({
  onRecorded,
}: {
  /** Called once the sale is saved; `pending` is true while the plan is still being recalculated. */
  onRecorded?: (sale: { symbol_id: string; shares: string }, pending: boolean) => void;
} = {}) {
  const queryClient = useQueryClient();
  const [selling, setSelling] = useState<{ sale: SuggestedSaleResponse; month: number } | null>(
    null,
  );
  const [notice, setNotice] = useState<string | null>(null);
  const stopPolling = useRef<(() => void) | null>(null);

  // Polling never outlives the page.
  useEffect(() => () => stopPolling.current?.(), []);

  /** Look at the newest snapshot every second until it differs from `before`, for at most 10 s. */
  function pollSnapshots(before: string | null) {
    stopPolling.current?.();
    let stopped = false;
    let busy = false;
    let elapsed = 0;
    const timer = setInterval(() => {
      elapsed += SNAPSHOT_POLL_MS;
      if (elapsed >= SNAPSHOT_POLL_MAX_MS) stop();
      if (busy) return;
      busy = true;
      newestSnapshot()
        .then(async (now) => {
          if (stopped || now === before) return;
          stop();
          await invalidateOperations(queryClient, ["listWithdrawalLifetimeSnapshots"]);
        })
        .catch(() => undefined)
        .finally(() => {
          busy = false;
        });
    }, SNAPSHOT_POLL_MS);
    function stop() {
      stopped = true;
      clearInterval(timer);
    }
    stopPolling.current = stop;
  }

  function start(sale: SuggestedSaleResponse, planMonth: number) {
    setNotice(null);
    setSelling({ sale, month: planMonth });
  }

  async function submit(body: TransactionBody) {
    if (body.type !== "sell") return;
    const before = await newestSnapshot().catch(() => null);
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
    onRecorded?.(
      { symbol_id: body.symbol_id, shares: String(body.quantity) },
      data.plan_pending === true,
    );
    await invalidateOperations(queryClient, [
      "getWithdrawalPlan",
      "listWithdrawalPlanHistory",
      "listWithdrawalBaseline",
      "getWithdrawalLongevity",
      "listWithdrawalLifetimeSnapshots",
      "listHoldings",
    ]);
    pollSnapshots(before);
  }

  const sheet = selling && {
    initialValues: sheetValues(selling.sale),
    recordSale: recordSaleOf(selling.sale, selling.month),
  };

  return { sheet, notice, start, submit, close: () => setSelling(null) };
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
