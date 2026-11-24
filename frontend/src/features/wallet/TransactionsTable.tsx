import type { TransactionListItem } from "@/api/generated";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { formatDate, formatMoney, formatPrice, formatShares } from "@/lib/format";
import { SOURCE_LABELS, TYPE_LABELS } from "./transactions";

const DASH = "–";
const HEADINGS = [
  "Date",
  "Type",
  "Symbol",
  "Quantity",
  "Price",
  "Amount",
  "Fees",
  "Source",
  "Actions",
] as const;
const RIGHT = new Set<string>(["Quantity", "Price", "Amount", "Fees"]);
const num = "py-3 pr-4 text-right tabular-nums";

/** What a screen reader hears for a row's actions: "Delete buy of <Symbol> on <date>". */
const describe = (tx: TransactionListItem) =>
  `${TYPE_LABELS[tx.type].toLowerCase()}${tx.symbol_name ? ` of ${tx.symbol_name}` : ""} on ${formatDate(tx.trade_date)}`;

function Row({
  tx,
  onEdit,
  onDelete,
}: {
  tx: TransactionListItem;
  onEdit?: (tx: TransactionListItem) => void;
  onDelete: (tx: TransactionListItem) => void;
}) {
  return (
    <tr className="border-b">
      <td className="py-3 pr-4">{formatDate(tx.trade_date)}</td>
      <td className="py-3 pr-4">
        <Badge variant={tx.type === "sell" || tx.type === "fee" ? "outline" : "secondary"}>
          {TYPE_LABELS[tx.type]}
        </Badge>
      </td>
      <td className="py-3 pr-4">
        {tx.symbol_name ? (
          <>
            {tx.symbol_name}
            {tx.ticker && <div className="text-xs text-muted-foreground">{tx.ticker}</div>}
          </>
        ) : (
          DASH
        )}
      </td>
      <td className={num}>{tx.quantity === null ? DASH : formatShares(tx.quantity)}</td>
      <td className={num}>{tx.price === null ? DASH : formatPrice(tx.price)}</td>
      <td className={num}>{formatMoney(tx.amount)}</td>
      <td className={num}>{formatMoney(tx.fees)}</td>
      <td className="py-3 pr-4">{SOURCE_LABELS[tx.source]}</td>
      <td className="py-3">
        <div className="flex justify-end gap-2">
          {/* The add/edit form (ticket 10) passes onEdit; until then Edit is a disabled stub. */}
          <Button
            variant="outline"
            className="h-8 px-3"
            disabled={!onEdit}
            title={onEdit ? undefined : "Editing arrives with the add/edit form"}
            aria-label={`Edit ${describe(tx)}`}
            onClick={() => onEdit?.(tx)}
          >
            Edit
          </Button>
          <Button
            variant="outline"
            className="h-8 px-3"
            aria-label={`Delete ${describe(tx)}`}
            onClick={() => onDelete(tx)}
          >
            Delete
          </Button>
        </div>
      </td>
    </tr>
  );
}

/** D05: one row per Transaction, newest first. Every figure is the API's value, formatted. */
export function TransactionsTable({
  items,
  onEdit,
  onDelete,
}: {
  items: TransactionListItem[];
  onEdit?: (tx: TransactionListItem) => void;
  onDelete: (tx: TransactionListItem) => void;
}) {
  return (
    <table className="w-full text-left text-sm">
      <caption className="sr-only">Transactions, newest first</caption>
      <thead>
        <tr className="border-b text-xs text-muted-foreground">
          {HEADINGS.map((heading) => (
            <th
              key={heading}
              scope="col"
              className={`pb-2 font-medium ${RIGHT.has(heading) || heading === "Actions" ? "pr-4 text-right" : "pr-4"}`}
            >
              {heading}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {items.map((tx) => (
          <Row key={tx.id} tx={tx} onEdit={onEdit} onDelete={onDelete} />
        ))}
      </tbody>
    </table>
  );
}
