import type { ParsedRowResponse } from "@/api/generated";
import { formatDate, formatMoney, formatPrice, formatShares } from "@/lib/format";

/** Parsed rows as the API sent them; only the display is formatted here. */
export function RowsTable({
  rows,
  label,
  withStatus = true,
}: {
  rows: ParsedRowResponse[];
  label: string;
  withStatus?: boolean;
}) {
  return (
    <div className="overflow-x-auto rounded-md border bg-card">
      <table className="w-full text-sm" aria-label={label}>
        <thead>
          <tr className="border-b text-left text-xs text-muted-foreground">
            <th className="p-2 font-medium">Line</th>
            <th className="p-2 font-medium">Type</th>
            <th className="p-2 font-medium">Date</th>
            <th className="p-2 font-medium">Product</th>
            <th className="p-2 font-medium">ISIN</th>
            <th className="p-2 text-right font-medium">Quantity</th>
            <th className="p-2 text-right font-medium">Price</th>
            <th className="p-2 text-right font-medium">Amount</th>
            <th className="p-2 text-right font-medium">Fees</th>
            {withStatus && <th className="p-2 font-medium">Status</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.fingerprint + r.line} className="border-b last:border-0">
              <td className="p-2">{r.line}</td>
              <td className="p-2">{r.kind}</td>
              <td className="p-2">{formatDate(r.trade_date)}</td>
              <td className="p-2">{r.product?.name ?? "–"}</td>
              <td className="p-2">{r.product?.isin ?? "–"}</td>
              <td className="p-2 text-right tabular-nums">
                {r.quantity === null ? "–" : formatShares(r.quantity)}
              </td>
              <td className="p-2 text-right tabular-nums">
                {r.price === null ? "–" : formatPrice(r.price)}
              </td>
              <td className="p-2 text-right tabular-nums">{formatMoney(r.amount, r.currency)}</td>
              <td className="p-2 text-right tabular-nums">
                {formatMoney(r.fees, r.fees_currency)}
              </td>
              {withStatus && <td className="p-2">{r.status}</td>}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
