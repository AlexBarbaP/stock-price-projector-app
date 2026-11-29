import { ChevronDown, FileText, Pencil, Trash2 } from "lucide-react";
import type { TransactionListItem } from "@/api/generated";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { formatDate, formatMoney, formatPrice, formatShares } from "@/lib/format";
import { DASH } from "./HoldingsTable";
import { SOURCE_LABELS, TYPE_LABELS } from "./transactions";

/** What a screen reader hears for a row's actions: "Delete buy of <Symbol> on <date>". */
const describe = (tx: TransactionListItem) =>
  `${TYPE_LABELS[tx.type].toLowerCase()}${tx.symbol_name ? ` of ${tx.symbol_name}` : ""} on ${formatDate(tx.trade_date)}`;

const isTrade = (tx: TransactionListItem) => tx.type === "buy" || tx.type === "sell";

/** D05: Buy and Sell outline, Dividend and Fee secondary. */
const TypeBadge = ({ tx }: { tx: TransactionListItem }) => (
  <Badge variant={isTrade(tx) ? "outline" : "secondary"}>{TYPE_LABELS[tx.type]}</Badge>
);

/** D05: an import is a secondary badge with a file icon; Manual is outline with a pen. */
const SourceBadge = ({ tx }: { tx: TransactionListItem }) =>
  tx.source === "manual" ? (
    <Badge variant="outline">
      <Pencil aria-hidden="true" />
      {SOURCE_LABELS.manual}
    </Badge>
  ) : (
    <Badge variant="secondary">
      <FileText aria-hidden="true" />
      {SOURCE_LABELS[tx.source]}
    </Badge>
  );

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
    <TableRow>
      <TableCell>{formatDate(tx.trade_date)}</TableCell>
      <TableCell>
        <TypeBadge tx={tx} />
      </TableCell>
      <TableCell>{tx.symbol_name ?? DASH}</TableCell>
      <TableCell align="right">{tx.quantity === null ? DASH : formatShares(tx.quantity)}</TableCell>
      <TableCell align="right">{tx.price === null ? DASH : formatPrice(tx.price)}</TableCell>
      <TableCell align="right">{formatMoney(tx.amount)}</TableCell>
      <TableCell align="right">{isTrade(tx) ? formatMoney(tx.fees) : DASH}</TableCell>
      <TableCell>
        <SourceBadge tx={tx} />
      </TableCell>
      <TableCell align="right">
        <span className="inline-flex gap-0.5">
          <Button
            variant="ghost"
            size="icon"
            disabled={!onEdit}
            aria-label={`Edit ${describe(tx)}`}
            onClick={() => onEdit?.(tx)}
          >
            <Pencil aria-hidden="true" />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            aria-label={`Delete ${describe(tx)}`}
            onClick={() => onDelete(tx)}
          >
            <Trash2 aria-hidden="true" />
          </Button>
        </span>
      </TableCell>
    </TableRow>
  );
}

/** The header row; the no-match state keeps it too. Date is the fixed newest-first order. */
export function TransactionsHeader() {
  return (
    <TableHeader>
      <TableRow>
        <TableHead aria-sort="descending">
          <span className="inline-flex items-center gap-1">
            Date
            <ChevronDown aria-hidden="true" className="size-3.5" />
          </span>
        </TableHead>
        <TableHead>Type</TableHead>
        <TableHead>Symbol</TableHead>
        <TableHead align="right">Quantity</TableHead>
        <TableHead align="right">Price</TableHead>
        <TableHead align="right">Amount</TableHead>
        <TableHead align="right">Fees</TableHead>
        <TableHead>Source</TableHead>
        <TableHead align="right">
          <span className="sr-only">Actions</span>
        </TableHead>
      </TableRow>
    </TableHeader>
  );
}

/** D05: one row per Transaction, newest first. Every figure is the API's value, formatted. */
export function TransactionsRows({
  items,
  onEdit,
  onDelete,
}: {
  items: TransactionListItem[];
  onEdit?: (tx: TransactionListItem) => void;
  onDelete: (tx: TransactionListItem) => void;
}) {
  return (
    <TableBody>
      {items.map((tx) => (
        <Row key={tx.id} tx={tx} onEdit={onEdit} onDelete={onDelete} />
      ))}
    </TableBody>
  );
}
