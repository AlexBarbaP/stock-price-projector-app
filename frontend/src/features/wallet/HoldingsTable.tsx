import { Link } from "@tanstack/react-router";
import type { HoldingResponse, HoldingsTotalsResponse } from "@/api/generated";
import {
  formatMoney,
  formatPrice,
  formatShares,
  formatSignedMoney,
  formatSignedPercent,
} from "@/lib/format";

const DASH = "–";

const money = (value: string | null) => (value === null ? DASH : formatMoney(value));
const gain = (value: string | null) => (value === null ? DASH : formatSignedMoney(value));
const pct = (value: string | null) => (value === null ? DASH : formatSignedPercent(value));

const HEADINGS = [
  "Symbol",
  "Shares",
  "Avg cost",
  "Cost basis",
  "Value",
  "Unrealized €",
  "Unrealized %",
  "Realized",
  "Dividends",
  "Fees",
] as const;

const num = "py-3 pr-4 text-right tabular-nums";

function Row({ row }: { row: HoldingResponse }) {
  return (
    <tr className="border-b">
      <th scope="row" className="py-3 pr-4 text-left font-normal">
        <Link
          to="/symbols/$symbolId"
          params={{ symbolId: row.symbol_id }}
          className="font-medium text-primary underline-offset-4 hover:underline"
        >
          {row.name ?? "Unknown Symbol"}
        </Link>
        {row.isin && <div className="text-xs text-muted-foreground">{row.isin}</div>}
      </th>
      <td className={num}>{formatShares(row.shares)}</td>
      <td className={num}>{formatPrice(row.average_cost)}</td>
      <td className={num}>{money(row.cost_basis)}</td>
      <td className={num}>{money(row.current_value)}</td>
      <td className={num}>{gain(row.unrealized_gain)}</td>
      <td className={num}>{pct(row.unrealized_gain_pct)}</td>
      <td className={num}>{money(row.realized_gain)}</td>
      <td className={num}>{money(row.dividends)}</td>
      <td className={`${num} pr-0`}>{money(row.fees_paid)}</td>
    </tr>
  );
}

/** D05: one row per Symbol and a bold totals row. Every figure is the API's value, formatted. */
export function HoldingsTable({
  rows,
  totals,
}: {
  rows: HoldingResponse[];
  totals: HoldingsTotalsResponse;
}) {
  return (
    <table className="w-full text-left text-sm">
      <caption className="sr-only">Holdings per Symbol</caption>
      <thead>
        <tr className="border-b text-xs text-muted-foreground">
          {HEADINGS.map((heading, n) => (
            <th
              key={heading}
              scope="col"
              className={`pb-2 font-medium ${n === 0 ? "pr-4" : "pr-4 text-right"}`}
            >
              {heading}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <Row key={row.symbol_id} row={row} />
        ))}
      </tbody>
      <tfoot>
        <tr className="font-semibold">
          <th scope="row" className="py-3 pr-4 text-left">
            Total
          </th>
          <td className={num} />
          <td className={num} />
          <td className={num}>{money(totals.cost_basis)}</td>
          <td className={num}>{money(totals.current_value)}</td>
          <td className={num}>{gain(totals.unrealized_gain)}</td>
          <td className={num}>{pct(totals.unrealized_gain_pct)}</td>
          <td className={num}>{money(totals.realized_gain)}</td>
          <td className={num}>{money(totals.dividends)}</td>
          <td className={`${num} pr-0`}>{money(totals.fees_paid)}</td>
        </tr>
      </tfoot>
    </table>
  );
}
