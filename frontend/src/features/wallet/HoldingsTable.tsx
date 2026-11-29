import { Link } from "@tanstack/react-router";
import { ChevronDown, ChevronsUpDown, ChevronUp } from "lucide-react";
import { useState, type ReactNode } from "react";
import type { HoldingResponse, HoldingsTotalsResponse } from "@/api/generated";
import {
  TableBody,
  TableCell,
  TableFooter,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  formatMoney,
  formatPrice,
  formatShares,
  formatSignedMoney,
  formatSignedPercent,
} from "@/lib/format";
import { compareDecimal } from "@/lib/decimal";
import { isZero, signTone } from "@/lib/tone";

export const DASH = "—";

const money = (value: string | null) => (value === null ? DASH : formatMoney(value));
const gain = (value: string | null) => (value === null ? DASH : formatSignedMoney(value));
const pct = (value: string | null) => (value === null ? DASH : formatSignedPercent(value));

type SortKey = "name" | "value" | "unrealized";
type Sort = { key: SortKey; direction: "ascending" | "descending" };

/** Display order only: the rows the API sent, rearranged; a row without a value goes last. */
function sortRows(rows: HoldingResponse[], { key, direction }: Sort): HoldingResponse[] {
  const sign = direction === "ascending" ? 1 : -1;
  const valueOf = (row: HoldingResponse) =>
    key === "value" ? row.current_value : row.unrealized_gain;
  return [...rows].sort((a, b) => {
    if (key === "name") return sign * (a.name ?? "").localeCompare(b.name ?? "", "nl");
    const left = valueOf(a);
    const right = valueOf(b);
    if (left === null || right === null) return left === null ? (right === null ? 0 : 1) : -1;
    return sign * compareDecimal(left, right);
  });
}

const SORT_ICON = {
  none: ChevronsUpDown,
  ascending: ChevronUp,
  descending: ChevronDown,
} as const;

function SortHead({
  label,
  column,
  sort,
  onSort,
  align = "right",
}: {
  label: string;
  column: SortKey;
  sort: Sort;
  onSort: (column: SortKey) => void;
  align?: "left" | "right";
}) {
  const state = sort.key === column ? sort.direction : "none";
  const Icon = SORT_ICON[state];
  return (
    <TableHead align={align} aria-sort={state}>
      <button
        type="button"
        onClick={() => onSort(column)}
        className="inline-flex items-center gap-1 font-medium"
      >
        {label}
        <Icon aria-hidden="true" className="size-3.5" />
      </button>
    </TableHead>
  );
}

const Num = ({ children, tone }: { children: ReactNode; tone?: string }) => (
  <TableCell align="right" className={tone}>
    {children}
  </TableCell>
);

function Row({ row }: { row: HoldingResponse }) {
  return (
    <TableRow>
      <TableCell>
        <div className="flex flex-col">
          <Link
            to="/symbols/$symbolId"
            params={{ symbolId: row.symbol_id }}
            className="font-medium text-foreground underline-offset-2 hover:underline"
          >
            {row.name ?? "Unknown Symbol"}
          </Link>
          {row.isin && (
            <span className="font-mono text-[11px] leading-[14px] text-muted-foreground">
              {row.isin}
            </span>
          )}
        </div>
      </TableCell>
      <Num>{formatShares(row.shares)}</Num>
      <Num>{formatPrice(row.average_cost)}</Num>
      <Num>{money(row.cost_basis)}</Num>
      <Num>{money(row.current_value)}</Num>
      <Num tone={signTone(row.unrealized_gain)}>{gain(row.unrealized_gain)}</Num>
      <Num tone={signTone(row.unrealized_gain)}>{pct(row.unrealized_gain_pct)}</Num>
      <Num tone={signTone(row.realized_gain)}>{gain(row.realized_gain)}</Num>
      <Num>{isZero(row.dividends) ? DASH : money(row.dividends)}</Num>
      <Num>{money(row.fees_paid)}</Num>
    </TableRow>
  );
}

const PLAIN = ["Shares", "Avg cost", "Cost basis"] as const;
const AFTER = ["Unrealized %", "Realized", "Dividends", "Fees"] as const;

/**
 * D05 Holdings rows and totals, inside the Holdings Table card. Every figure is the API's value,
 * formatted; the order is Value, highest first, until the owner sorts by another column.
 */
export function HoldingsTable({
  rows,
  totals,
}: {
  rows: HoldingResponse[];
  totals: HoldingsTotalsResponse;
}) {
  const [sort, setSort] = useState<Sort>({ key: "value", direction: "descending" });
  const onSort = (key: SortKey) =>
    setSort((current) =>
      current.key === key
        ? { key, direction: current.direction === "ascending" ? "descending" : "ascending" }
        : { key, direction: key === "name" ? "ascending" : "descending" },
    );
  const head = { sort, onSort };
  return (
    <>
      <caption className="sr-only">Holdings per symbol, in euro</caption>
      <TableHeader>
        <TableRow>
          <SortHead label="Symbol" column="name" align="left" {...head} />
          {PLAIN.map((label) => (
            <TableHead key={label} align="right">
              {label}
            </TableHead>
          ))}
          <SortHead label="Value" column="value" {...head} />
          <SortHead label="Unrealized €" column="unrealized" {...head} />
          {AFTER.map((label) => (
            <TableHead key={label} align="right">
              {label}
            </TableHead>
          ))}
        </TableRow>
      </TableHeader>
      <TableBody>
        {sortRows(rows, sort).map((row) => (
          <Row key={row.symbol_id} row={row} />
        ))}
      </TableBody>
      {rows.length > 0 && (
        <TableFooter>
          <TableRow>
            <TableCell>Total</TableCell>
            <TableCell />
            <TableCell />
            <Num>{money(totals.cost_basis)}</Num>
            <Num>{money(totals.current_value)}</Num>
            <Num tone={signTone(totals.unrealized_gain)}>{gain(totals.unrealized_gain)}</Num>
            <Num tone={signTone(totals.unrealized_gain)}>{pct(totals.unrealized_gain_pct)}</Num>
            <Num tone={signTone(totals.realized_gain)}>{gain(totals.realized_gain)}</Num>
            <Num>{isZero(totals.dividends) ? DASH : money(totals.dividends)}</Num>
            <Num>{money(totals.fees_paid)}</Num>
          </TableRow>
        </TableFooter>
      )}
    </>
  );
}
