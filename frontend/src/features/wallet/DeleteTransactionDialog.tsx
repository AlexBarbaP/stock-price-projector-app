import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useState } from "react";
import type { DeleteTransactionError, TransactionListItem } from "@/api/generated";
import { deleteTransactionMutation } from "@/api/generated/@tanstack/react-query.gen";
import { Button } from "@/components/ui/button";
import { formatDate, formatMoney, formatShares } from "@/lib/format";
import { TYPE_LABELS } from "./transactions";

const REFRESHED = ["listTransactions", "listHoldings", "getHolding"];

function refreshLedgerViews(queryClient: ReturnType<typeof useQueryClient>) {
  return queryClient.invalidateQueries({
    predicate: ({ queryKey }) => {
      const head = queryKey[0];
      return (
        typeof head === "object" &&
        head !== null &&
        "_id" in head &&
        typeof head._id === "string" &&
        REFRESHED.includes(head._id)
      );
    },
  });
}

const FALLBACK = "Could not delete the transaction. Try again.";

/** A refusal in words: D05's sentence built from the structured negative-holding fields. */
function refusalMessage(error: DeleteTransactionError): string {
  if (error.type === "negative-holding" && "held" in error) {
    const { held, requested, trade_date } = error;
    return `You hold ${formatShares(held)} shares on ${formatDate(trade_date)}; you can't sell ${formatShares(requested)}.`;
  }
  return error.detail || FALLBACK;
}

/** Confirms a delete. A refusal (negative holding, a race) stays in the dialog as an alert. */
export function DeleteTransactionDialog({
  transaction,
  onClose,
}: {
  transaction: TransactionListItem;
  onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const titleId = useId();
  const [message, setMessage] = useState<string | null>(null);
  const remove = useMutation({
    ...deleteTransactionMutation(),
    onSuccess: async () => {
      await refreshLedgerViews(queryClient);
      onClose();
    },
    onError: (error) => setMessage(refusalMessage(error)),
  });
  const what = TYPE_LABELS[transaction.type].toLowerCase();
  return (
    <div
      role="alertdialog"
      aria-modal="true"
      aria-labelledby={titleId}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
      onKeyDown={(e) => e.key === "Escape" && onClose()}
    >
      <div className="w-full max-w-md rounded-lg border bg-card p-6 shadow-lg">
        <h2 id={titleId} className="text-lg font-semibold">
          Delete transaction
        </h2>
        <p className="mt-2 text-sm">
          Delete this {what}
          {transaction.symbol_name ? ` of ${transaction.symbol_name}` : ""} on{" "}
          {formatDate(transaction.trade_date)} ({formatMoney(transaction.amount)})? Your holdings
          are recalculated.
        </p>
        {message && (
          <p role="alert" className="mt-3 text-sm text-destructive">
            {message}
          </p>
        )}
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="outline" onClick={onClose} autoFocus>
            Cancel
          </Button>
          <Button
            variant="default"
            disabled={remove.isPending}
            onClick={() => {
              setMessage(null);
              remove.mutate({ path: { transaction_id: transaction.id } });
            }}
          >
            Delete
          </Button>
        </div>
      </div>
    </div>
  );
}
