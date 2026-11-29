import { Link } from "@tanstack/react-router";
import { Calendar, Wallet } from "lucide-react";
import type { Box3EstimateResponse } from "@/api/generated";
import { EmptyState } from "@/components/EmptyState";
import {
  Table,
  TableBody,
  TableCell,
  TableFooter,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatDate, formatMoney, formatPrice, formatShares } from "@/lib/format";
import { symbolLabel } from "./box3";

type Line = Box3EstimateResponse["lines"][number];

function SymbolCell({ line }: { line: Line }) {
  return (
    <div className="flex flex-col">
      <Link
        to="/symbols/$symbolId"
        params={{ symbolId: line.symbol_id }}
        className="font-medium text-foreground underline-offset-2 hover:underline"
      >
        {line.name ?? symbolLabel(line)}
      </Link>
      {line.isin && (
        <span className="font-mono text-[11px] leading-[14px] text-muted-foreground">
          {line.isin}
        </span>
      )}
    </div>
  );
}

function PriceCell({ line }: { line: Line }) {
  if (line.price === null || line.price_date === null) {
    return <span className="text-status-warning-text">No price</span>;
  }
  return (
    <div className="flex flex-col items-end">
      <span>{formatPrice(line.price)}</span>
      <span className="text-caption text-muted-foreground">
        close {formatDate(line.price_date)}
      </span>
    </div>
  );
}

/** D07: the holdings on 1 January with the price used and the value; every figure is the API's. */
export function Box3Holdings({ data }: { data: Box3EstimateResponse }) {
  const day = formatDate(data.value_date);
  const title = `Value on ${day}`;
  if (!data.value_date_reached) {
    return (
      <Table
        title={title}
        titleSize="section"
        empty={
          <EmptyState
            icon={Calendar}
            headingLevel={3}
            smallTitle
            title={`No value for ${day} yet`}
            description={`${day} is still ahead. The holdings and their prices appear here once that date has passed.`}
            className="py-8"
          />
        }
      />
    );
  }
  if (data.lines.length === 0) {
    // Undrawn (W15): nothing was held on that date.
    return (
      <Table
        title={title}
        titleSize="section"
        empty={
          <EmptyState
            icon={Wallet}
            headingLevel={3}
            smallTitle
            title={`No holdings on ${day}`}
            description="Nothing was held on that date, so there is no value to show."
            className="py-8"
          />
        }
      />
    );
  }
  const incomplete = data.lines.some((l) => l.price === null);
  return (
    <Table
      title={title}
      titleSize="section"
      actions={
        <span className="text-small text-muted-foreground">Value = shares × price used</span>
      }
    >
      <TableHeader>
        <TableRow>
          <TableHead>Symbol</TableHead>
          <TableHead align="right">Shares</TableHead>
          <TableHead align="right">Last close on or before 1 Jan</TableHead>
          <TableHead align="right">Value</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {data.lines.map((l) => (
          <TableRow key={l.symbol_id}>
            <TableCell className="h-12">
              <SymbolCell line={l} />
            </TableCell>
            <TableCell align="right" className="h-12">
              {formatShares(l.shares)}
            </TableCell>
            <TableCell align="right" className="h-12">
              <PriceCell line={l} />
            </TableCell>
            <TableCell align="right" className="h-12">
              {l.value !== null ? formatMoney(l.value) : "—"}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
      <TableFooter>
        <TableRow>
          <TableCell colSpan={3}>{title}</TableCell>
          <TableCell align="right">
            {formatMoney(data.value_on_1_january)}
            {incomplete && <span className="text-status-warning-text"> (incomplete)</span>}
          </TableCell>
        </TableRow>
      </TableFooter>
    </Table>
  );
}
