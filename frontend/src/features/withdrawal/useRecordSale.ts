import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import {
  listWithdrawalLifetimeSnapshots,
  recordWithdrawalSale,
  type SuggestedSaleResponse,
} from "@/api/generated";
import { invalidateOperations } from "@/features/wallet/ledgerViews";
import type { TransactionBody } from "@/features/wallet/TransactionFormSheet";

/** Today as the date input's value (the owner's local day); the owner corrects it to the fill. */
export function todayInput(): string {
  const d = new Date();
  const two = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`;
}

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
export function useRecordSale() {
  const queryClient = useQueryClient();
  const [selling, setSelling] = useState<SuggestedSaleResponse | null>(null);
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

  function start(sale: SuggestedSaleResponse) {
    setNotice(null);
    setSelling(sale);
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
