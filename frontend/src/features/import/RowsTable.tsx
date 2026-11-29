import type { ReactNode } from "react";
import type { ParsedRowResponse } from "@/api/generated";
import { Badge } from "@/components/ui/badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatDate, formatMoney, formatPrice, formatShares } from "@/lib/format";
import { cn } from "@/lib/utils";
import { ProductName } from "./StepFooter";
import { kindLabels } from "./labels";

type LastColumn = "status" | "imported-earlier" | "none";

/** The last column: the row's status, or when a skipped row was imported before. */
function LastCell({ row, column }: { row: ParsedRowResponse; column: LastColumn }) {
  if (column === "status") {
    return row.status === "new" ? (
      <Badge variant="info">New</Badge>
    ) : (
      <Badge variant="secondary">Duplicate</Badge>
    );
  }
  return (
    <span className="flex items-center gap-2">
      <Badge variant="secondary">Skipped</Badge>
      {row.imported_on && <span className="text-small">{`on ${formatDate(row.imported_on)}`}</span>}
    </span>
  );
}

/** Parsed rows as the API sent them (.ep-table dense); only the display is formatted here. */
export function RowsTable({
  rows,
  title,
  actions,
  last = "status",
  muted = false,
  empty,
}: {
  rows: ParsedRowResponse[];
  title: string;
  actions?: ReactNode;
  last?: LastColumn;
  /** Skipped rows: every cell in muted text. */
  muted?: boolean;
  empty?: ReactNode;
}) {
  return (
    <Table title={title} titleAs="h3" actions={actions} empty={empty}>
      <TableHeader>
        <TableRow>
          <TableHead className="w-14">Line</TableHead>
          <TableHead>Type</TableHead>
          <TableHead>Date</TableHead>
          <TableHead>Product</TableHead>
          <TableHead align="right">Quantity</TableHead>
          <TableHead align="right">Price</TableHead>
          <TableHead align="right">Amount</TableHead>
          <TableHead align="right">Fees</TableHead>
          {last === "status" && <TableHead>Status</TableHead>}
          {last === "imported-earlier" && <TableHead>Imported earlier</TableHead>}
        </TableRow>
      </TableHeader>
      <TableBody className={cn(muted && "text-muted-foreground")}>
        {rows.map((r) => (
          <TableRow key={r.fingerprint + r.line}>
            <TableCell className="text-muted-foreground">{r.line}</TableCell>
            <TableCell>
              <Badge variant="outline">{kindLabels[r.kind]}</Badge>
            </TableCell>
            <TableCell>{formatDate(r.trade_date)}</TableCell>
            <TableCell className="py-1">
              {r.product ? (
                <ProductName name={r.product.name} isin={r.product.isin} muted={muted} />
              ) : (
                "–"
              )}
            </TableCell>
            <TableCell align="right">
              {r.quantity === null ? "–" : formatShares(r.quantity)}
            </TableCell>
            <TableCell align="right">
              {r.price === null ? "–" : formatPrice(r.price, r.currency)}
            </TableCell>
            <TableCell align="right">{formatMoney(r.amount, r.currency)}</TableCell>
            <TableCell align="right">{formatMoney(r.fees, r.fees_currency)}</TableCell>
            {last !== "none" && (
              <TableCell>
                <LastCell row={r} column={last} />
              </TableCell>
            )}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
