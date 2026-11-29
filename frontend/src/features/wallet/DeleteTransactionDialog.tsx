import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { useState } from "react";
import type { DeleteTransactionError, TransactionListItem } from "@/api/generated";
import { deleteTransactionMutation } from "@/api/generated/@tanstack/react-query.gen";
import { Alert } from "@/components/ui/alert";
import { ConfirmDialog } from "@/components/ui/alert-dialog";
import { formatDate, formatMoney, formatShares } from "@/lib/format";
import { refreshLedgerViews } from "./ledgerViews";
import { oversellMessage } from "./refusals";
import { SOURCE_LABELS, TYPE_LABELS } from "./transactions";

const FALLBACK = "Could not delete the transaction. Try again.";

/** A refusal in words (undrawn, W15): the negative-holding sentence with its date, or the detail. */
function refusalMessage(error: DeleteTransactionError): string {
  if (error.type === "negative-holding" && "held" in error) {
    return oversellMessage(error);
  }
  return error.detail || FALLBACK;
}

/**
 * D05 DeleteConfirm: "Buy · 6 nov 2026 · 5 × Example S&P 500 UCITS ETF (Acc) · € 486,00 · Manual."
 * A dividend or fee has no quantity, and a fee may have no Symbol: those parts are left out.
 */
export function transactionSummary(tx: TransactionListItem): string {
  const what =
    tx.symbol_name && tx.quantity !== null
      ? `${formatShares(tx.quantity)} × ${tx.symbol_name}`
      : tx.symbol_name;
  return [
    TYPE_LABELS[tx.type],
    formatDate(tx.trade_date),
    what,
    formatMoney(tx.amount),
    SOURCE_LABELS[tx.source],
  ]
    .filter(Boolean)
    .join(" · ");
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
  const [message, setMessage] = useState<string | null>(null);
  const remove = useMutation({
    ...deleteTransactionMutation(),
    onSuccess: async () => {
      await refreshLedgerViews(queryClient);
      onClose();
    },
    onError: (error) => setMessage(refusalMessage(error)),
  });
  return (
    <ConfirmDialog
      open
      onOpenChange={(open) => !open && onClose()}
      title="Delete this transaction?"
      description={`${transactionSummary(transaction)}. Holdings and the plan are recalculated. This can't be undone.`}
      confirmLabel="Delete transaction"
      confirmIcon={<Trash2 aria-hidden="true" />}
      pending={remove.isPending}
      onConfirm={() => {
        setMessage(null);
        remove.mutate({ path: { transaction_id: transaction.id } });
      }}
    >
      {message && <Alert tone="error">{message}</Alert>}
    </ConfirmDialog>
  );
}
