import { Link } from "@tanstack/react-router";
import { Check, ChevronDown, ChevronUp, MinusCircle } from "lucide-react";
import { useState, type ReactNode } from "react";
import type {
  NotNeededEtfResponse,
  PlanMonthResponse,
  PlanResponse,
  RecordedSaleResponse,
  SkippedEtfResponse,
  SuggestedSaleResponse,
} from "@/api/generated";
import { AdviceNotice } from "@/components/AdviceNotice";
import { LABEL_TEXT, ValuationLabelBadge } from "@/components/ValuationLabelBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  formatMoney,
  formatMultiplier,
  formatPrice,
  formatScore,
  formatShares,
  formatShortDate,
} from "@/lib/format";
import { isZero } from "@/lib/tone";
import { cn } from "@/lib/utils";
import { NOTHING_TO_SELL_CLAUSE, SKIP_TEXT, monthLongName, monthName } from "./text";

export type SymbolInfo = { name: string; isin: string | null };
export type SymbolOf = (symbolId: string) => SymbolInfo;
export type OnRecord = (sale: SuggestedSaleResponse, month: number) => void;

const SUB = "block text-small text-muted-foreground";
const MUTED_DASH = "text-muted-foreground";

/** The ETF's name over its ISIN in mono (bundle.css .ep-sym). */
function Sym({ symbol, note, muted }: { symbol: SymbolInfo; note?: string; muted?: boolean }) {
  const isin = [symbol.isin, note].filter(Boolean).join(" · ");
  return (
    <div className="flex min-w-0 flex-col">
      <b className={cn("font-semibold whitespace-normal", muted && "text-muted-foreground")}>
        {symbol.name}
      </b>
      {isin && (
        <span className="font-mono text-[11px] leading-[14px] text-muted-foreground">{isin}</span>
      )}
    </div>
  );
}

function SymWithLabel({
  symbol,
  label,
  score,
  muted,
}: {
  symbol: SymbolInfo;
  label: SuggestedSaleResponse["label"];
  score: number | null | undefined;
  muted?: boolean;
}) {
  return (
    <div className="flex items-center gap-2">
      <Sym symbol={symbol} muted={muted} />
      {label && <ValuationLabelBadge label={label} score={score} />}
    </div>
  );
}

function RecordedCells({ sale, symbol }: { sale: RecordedSaleResponse; symbol: SymbolInfo }) {
  return (
    <>
      <TableCell className="whitespace-normal">
        <Sym symbol={symbol} note={`sold ${formatShortDate(sale.trade_date)}`} />
      </TableCell>
      <TableCell align="right">{formatShares(sale.shares)}</TableCell>
      <TableCell align="right" className="text-muted-foreground">
        {formatPrice(sale.fill_price)} <span className="text-small">fill</span>
      </TableCell>
      <TableCell align="right">
        {formatMoney(sale.net_proceeds)}{" "}
        <span className="text-small text-muted-foreground">net</span>
      </TableCell>
      <TableCell>
        <Badge variant="success">
          <Check aria-hidden="true" />
          Recorded
        </Badge>
      </TableCell>
      <TableCell>
        <Link to="/wallet" className="text-small text-primary underline underline-offset-2">
          View in wallet
        </Link>
      </TableCell>
    </>
  );
}

type Emphasis = "first" | "current" | "later";
const RECORD_VARIANT = { first: "default", current: "outline", later: "ghost" } as const;

function SaleCells({
  sale,
  symbol,
  current,
  emphasis,
  onRecord,
}: {
  sale: SuggestedSaleResponse;
  symbol: SymbolInfo;
  current: boolean;
  emphasis: Emphasis;
  onRecord: ((sale: SuggestedSaleResponse) => void) | undefined;
}) {
  const strong = current ? "font-semibold" : undefined;
  return (
    <>
      <TableCell className="whitespace-normal">
        <SymWithLabel symbol={symbol} label={sale.label} score={sale.score} />
      </TableCell>
      <TableCell align="right" className={strong}>
        {formatShares(sale.shares)}
        {sale.previous_shares != null && (
          <Badge
            variant="info"
            className="ml-1.5 align-middle font-medium"
            title={`Was ${formatShares(sale.previous_shares)} before the plan updated`}
          >
            was {formatShares(sale.previous_shares)}
          </Badge>
        )}
      </TableCell>
      <TableCell align="right" className={strong}>
        {formatPrice(sale.limit_price)}
      </TableCell>
      <TableCell align="right">{formatMoney(sale.amount)}</TableCell>
      <TableCell>
        <Badge variant="outline">Planned</Badge>
      </TableCell>
      <TableCell>
        {onRecord && (
          <Button
            size="sm"
            variant={RECORD_VARIANT[emphasis]}
            aria-label={`Record sale of ${symbol.name}`}
            onClick={() => onRecord(sale)}
          >
            {emphasis === "first" && <Check aria-hidden="true" />}
            Record sale
          </Button>
        )}
      </TableCell>
    </>
  );
}

function SkippedCells({ skip, symbol }: { skip: SkippedEtfResponse; symbol: SymbolInfo }) {
  return (
    <>
      <TableCell className="whitespace-normal">
        <SymWithLabel symbol={symbol} label={skip.label} score={skip.score} muted />
      </TableCell>
      <TableCell align="right" className={MUTED_DASH}>
        —
      </TableCell>
      <TableCell align="right" className={MUTED_DASH}>
        —
      </TableCell>
      <TableCell align="right" className={MUTED_DASH}>
        —
      </TableCell>
      <TableCell colSpan={2} className="pr-5 whitespace-normal">
        <span className="text-small text-muted-foreground">Skipped — {SKIP_TEXT[skip.reason]}</span>
      </TableCell>
    </>
  );
}

/** "24 × Example Health Care on 3 nov" for each recorded sale. */
function alreadyRecorded(recorded: RecordedSaleResponse[], symbolOf: SymbolOf) {
  if (recorded.length === 0) return "";
  const sales = recorded.map(
    (r) =>
      `${formatShares(r.shares)} × ${symbolOf(r.symbol_id).name} on ${formatShortDate(r.trade_date)}`,
  );
  return ` Already recorded: ${sales.join(", ")}.`;
}

/** Only the designed underpriced month names its recorded sales in a sentence, not in rows. */
const foldsRecorded = (month: PlanMonthResponse) =>
  month.nothing_to_sell === "portfolio-underpriced";

function NothingCells({ month, symbolOf }: { month: PlanMonthResponse; symbolOf: SymbolOf }) {
  const reason = month.nothing_to_sell;
  if (!reason) return null;
  return (
    <TableCell colSpan={6} className="whitespace-normal">
      <div className="flex flex-wrap items-center gap-2">
        <MinusCircle aria-hidden="true" className="size-4 text-valuation-underpriced" />
        <b className="font-semibold">
          {month.kind === "current" ? "Nothing to sell this month" : "Nothing to sell"}
        </b>
        <span className="text-small text-muted-foreground">
          — {NOTHING_TO_SELL_CLAUSE[reason]}
          {foldsRecorded(month) && alreadyRecorded(month.recorded ?? [], symbolOf)}
        </span>
      </div>
    </TableCell>
  );
}

function ShortfallCells({ month, previous }: { month: PlanMonthResponse; previous: number }) {
  const name = monthLongName(month.month);
  const last = month.months_left === 1;
  const into =
    last && month.still_to_withdraw_at_start != null
      ? `, which is now everything still to withdraw (${formatMoney(month.still_to_withdraw_at_start)})`
      : "";
  return (
    <TableCell colSpan={6} className="py-2.5 whitespace-normal">
      <b className="font-semibold">Shortfall spread into {name}</b>
      <div className="max-w-[640px] text-small text-muted-foreground">
        {monthLongName(previous)}&apos;s unsold {formatMoney(month.carried_in ?? "0")} moves into{" "}
        {name}&apos;s base{into}. If an ETF is On price or Overpriced in {name}, the plan suggests a
        sale scaled to its label. If not, nothing is sold and the shortfall{" "}
        {last ? "ends with the year" : "spreads over the months after"}.
      </div>
    </TableCell>
  );
}

function MonthCell({
  month,
  year,
  rows,
}: {
  month: PlanMonthResponse;
  year: number;
  rows: number;
}) {
  return (
    <TableCell rowSpan={rows} className="pt-3 align-top">
      <b className="block font-semibold">
        {monthName(month.month)} {year}
      </b>
      {month.kind === "current" && (
        <Badge variant="info" className="mt-1">
          This month
        </Badge>
      )}
      {month.kind === "future" && month.month === 12 && (
        <span className="text-small text-muted-foreground">last month</span>
      )}
    </TableCell>
  );
}

function LabelCell({ month, rows }: { month: PlanMonthResponse; rows: number }) {
  return (
    <TableCell rowSpan={rows} className="pt-3 align-top">
      {month.portfolio_label && <ValuationLabelBadge label={month.portfolio_label} />}
      {month.multiplier != null && (
        <div className="tnum mt-1 font-semibold">× {formatMultiplier(month.multiplier)}</div>
      )}
      {month.base_amount != null && (
        <div className="text-small text-muted-foreground">
          base {formatMoney(month.base_amount)}
        </div>
      )}
    </TableCell>
  );
}

/** The current month's withdrawn amount: its sales "recorded" and its counted dividends. */
function RecordedLines({ month }: { month: PlanMonthResponse }) {
  if (month.withdrawn_sales == null || month.withdrawn_dividends == null) {
    return isZero(month.withdrawn) ? null : (
      <span className={SUB}>{formatMoney(month.withdrawn)} recorded</span>
    );
  }
  return (
    <>
      {!isZero(month.withdrawn_sales) && (
        <span className={SUB}>{formatMoney(month.withdrawn_sales)} recorded</span>
      )}
      {!isZero(month.withdrawn_dividends) && (
        <span className={SUB}>{formatMoney(month.withdrawn_dividends)} dividends</span>
      )}
    </>
  );
}

function AmountCell({ month, rows }: { month: PlanMonthResponse; rows: number }) {
  const past = month.kind === "past";
  const shown = past ? month.withdrawn : (month.amount ?? "0");
  const hasSales = month.sales.length > 0;
  return (
    <TableCell rowSpan={rows} align="right" className="pt-3 align-top">
      <b className="tnum block font-semibold">{formatMoney(shown)}</b>
      {past && <span className={SUB}>withdrawn</span>}
      {month.kind === "current" && <RecordedLines month={month} />}
      {month.kind === "current" && hasSales && month.still_to_sell != null && (
        <span className="block text-small font-medium">
          ≈ {formatMoney(month.still_to_sell)} to sell
        </span>
      )}
      {hasSales && month.not_covered != null && !isZero(month.not_covered) && (
        <>
          <span className={SUB}>{formatMoney(month.not_covered)} not covered</span>
          <span className={SUB}>(whole shares)</span>
        </>
      )}
      {month.kind === "future" && !hasSales && <span className={SUB}>at today&apos;s labels</span>}
    </TableCell>
  );
}

/** The sale lines of one month, in the design's order: recorded, why nothing, planned, skipped. */
function saleLines({
  month,
  previous,
  symbolOf,
  onRecord,
}: {
  month: PlanMonthResponse;
  previous: PlanMonthResponse | undefined;
  symbolOf: SymbolOf;
  onRecord: OnRecord | undefined;
}): { key: string; cells: ReactNode }[] {
  const current = month.kind === "current";
  // Underpriced (D09 Plan-nothing-to-sell): the recorded sales are named in the "why" line.
  const recorded = foldsRecorded(month) ? [] : (month.recorded ?? []);
  const lines: { key: string; cells: ReactNode }[] = recorded.map((r) => ({
    key: `rec-${r.transaction_id}`,
    cells: <RecordedCells sale={r} symbol={symbolOf(r.symbol_id)} />,
  }));
  // A carried-in amount is explained on the current month (story 105) and on a future month
  // after a month with nothing to sell; a future month's own "why nothing" gives way to it.
  const carried = month.carried_in != null && !isZero(month.carried_in);
  const futureShortfall = carried && month.kind === "future" && previous?.nothing_to_sell != null;
  if (previous && carried && (current || futureShortfall)) {
    lines.push({
      key: "shortfall",
      cells: <ShortfallCells month={month} previous={previous.month} />,
    });
  }
  if (month.nothing_to_sell && !futureShortfall) {
    lines.push({ key: "nothing", cells: <NothingCells month={month} symbolOf={symbolOf} /> });
  }
  month.sales.forEach((s, i) => {
    const emphasis: Emphasis = !current ? "later" : i === 0 ? "first" : "current";
    lines.push({
      key: `sale-${s.symbol_id}`,
      cells: (
        <SaleCells
          sale={s}
          symbol={symbolOf(s.symbol_id)}
          current={current}
          emphasis={emphasis}
          onRecord={onRecord && ((sale) => onRecord(sale, month.month))}
        />
      ),
    });
  });
  if (!futureShortfall) {
    for (const k of month.skipped) {
      lines.push({
        key: `skip-${k.symbol_id}`,
        cells: <SkippedCells skip={k} symbol={symbolOf(k.symbol_id)} />,
      });
    }
  }
  if (lines.length === 0) {
    lines.push({
      key: "none",
      cells: (
        <TableCell colSpan={6} className="text-small text-muted-foreground">
          No sale recorded
        </TableCell>
      ),
    });
  }
  return lines;
}

function MonthRows(props: {
  month: PlanMonthResponse;
  previous: PlanMonthResponse | undefined;
  year: number;
  symbolOf: SymbolOf;
  onRecord: OnRecord | undefined;
}) {
  const { month, year } = props;
  const lines = saleLines(props);
  const current = month.kind === "current";
  return (
    <>
      {lines.map((line, i) => (
        <TableRow
          key={line.key}
          emphasis={current ? "current" : undefined}
          aria-current={current ? "date" : undefined}
          className="align-middle"
        >
          {i === 0 && (
            <>
              <MonthCell month={month} year={year} rows={lines.length} />
              <LabelCell month={month} rows={lines.length} />
              <AmountCell month={month} rows={lines.length} />
            </>
          )}
          {line.cells}
        </TableRow>
      ))}
    </>
  );
}

function PastSummary({
  plan,
  past,
  open,
  onToggle,
}: {
  plan: PlanResponse;
  past: PlanMonthResponse[];
  open: boolean;
  onToggle: () => void;
}) {
  const s = plan.summary;
  const first = past[0].month;
  const last = past[past.length - 1].month;
  const range = first === last ? monthName(first) : `${monthName(first)} – ${monthName(last)}`;
  const count = s?.past_months ?? past.length;
  const Chevron = open ? ChevronUp : ChevronDown;
  return (
    <TableRow>
      <TableCell colSpan={9} className="bg-muted">
        <div className="flex items-center justify-between gap-2">
          <span className="text-small">
            <b className="font-semibold">
              {range} {plan.year}
            </b>{" "}
            <span className="text-muted-foreground">
              · {count} {count === 1 ? "month" : "months"} · actual withdrawn
            </span>{" "}
            {s?.past_withdrawn_sales != null ? (
              <>
                <b className="tnum font-semibold">{formatMoney(s.past_withdrawn_sales)}</b>{" "}
                <span className="text-muted-foreground">
                  in sales + {formatMoney(s.past_withdrawn_dividends ?? "0")} dividends
                </span>
              </>
            ) : (
              <span className="text-muted-foreground">by month below</span>
            )}
          </span>
          <Button variant="ghost" size="sm" aria-expanded={open} onClick={onToggle}>
            <Chevron aria-hidden="true" />
            {open ? "Hide past months" : "Show past months"}
          </Button>
        </div>
      </TableCell>
    </TableRow>
  );
}

function notNeededText(notNeeded: NotNeededEtfResponse[], symbolOf: SymbolOf) {
  if (notNeeded.length === 0) return "";
  const names = notNeeded.map(
    (n) => `${symbolOf(n.symbol_id).name} (${LABEL_TEXT[n.label]}, ${formatScore(n.score)})`,
  );
  const last = names.pop();
  const list = names.length ? `${names.join(", ")} and ${last}` : last;
  const verb = notNeeded.length === 1 ? "isn't" : "aren't";
  return `${list} ${verb} needed this month: the higher-scored ETFs cover the amount.`;
}

function laterMonthsText(future: PlanMonthResponse[]) {
  if (future.length === 0) return "";
  const withPrices = future.some((m) => m.sales.length > 0);
  const what = withPrices ? "today's labels and limit prices" : "today's labels";
  const first = monthLongName(future[0].month);
  if (future.length === 1) {
    return `${first} uses ${what}; it changes as prices, sales and settings change.`;
  }
  const last = monthLongName(future[future.length - 1].month);
  return `${first} to ${last} use ${what}; they change as prices, sales and settings change.`;
}

function Footer({ months, symbolOf }: { months: PlanMonthResponse[]; symbolOf: SymbolOf }) {
  const current = months.find((m) => m.kind === "current");
  const help = [
    laterMonthsText(months.filter((m) => m.kind === "future")),
    notNeededText(current?.not_needed ?? [], symbolOf),
  ]
    .filter(Boolean)
    .join(" ");
  return (
    <div className="flex flex-col gap-2 border-t border-border px-5 pt-3 pb-4">
      {help && <p className="text-small text-muted-foreground">{help}</p>}
      <AdviceNotice />
    </div>
  );
}

/**
 * D09 Month by month (WP-12 to WP-27): one row per sale line; the month, label and amount cells
 * span a month's lines. Past months fold into one summary row. Without `onRecord` (a stored
 * snapshot) there are no Record sale buttons.
 */
export function MonthTable({
  plan,
  symbolOf,
  onRecord,
}: {
  plan: PlanResponse;
  symbolOf: SymbolOf;
  onRecord?: OnRecord;
}) {
  const [showPast, setShowPast] = useState(false);
  const months = plan.months ?? [];
  const past = months.filter((m) => m.kind === "past");
  return (
    <Card aria-labelledby="months-heading" className="col-span-12 overflow-hidden">
      <div className="px-5 pt-4 pb-3">
        <h2 id="months-heading" className="text-card-title">
          Month by month
        </h2>
        <p className="mt-0.5 text-small text-muted-foreground">
          Most overpriced ETF first. Whole shares. The limit price is the high target for a 1-month
          sell window. Place the limit order at your broker, then record the sale.
        </p>
      </div>
      <div className="border-t border-border">
        <Table bare className="[&_td]:px-2 [&_th]:px-2">
          <caption className="sr-only">
            Withdrawal plan per month for the rest of {plan.year}
          </caption>
          <TableHeader>
            <TableRow>
              <TableHead className="w-[104px]">Month</TableHead>
              <TableHead className="w-[136px]">Portfolio label · scaling</TableHead>
              <TableHead align="right" className="w-[120px]">
                Suggested amount
              </TableHead>
              <TableHead>Sale</TableHead>
              <TableHead align="right">Shares</TableHead>
              <TableHead align="right">Limit price</TableHead>
              <TableHead align="right">≈ Value</TableHead>
              <TableHead>Status</TableHead>
              <TableHead>
                <span className="sr-only">Action</span>
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {past.length > 0 && (
              <PastSummary
                plan={plan}
                past={past}
                open={showPast}
                onToggle={() => setShowPast((v) => !v)}
              />
            )}
            {months.map((m, i) =>
              m.kind === "past" && !showPast ? null : (
                <MonthRows
                  key={m.month}
                  month={m}
                  previous={i > 0 ? months[i - 1] : undefined}
                  year={plan.year}
                  symbolOf={symbolOf}
                  onRecord={onRecord}
                />
              ),
            )}
          </TableBody>
        </Table>
      </div>
      <Footer months={months} symbolOf={symbolOf} />
    </Card>
  );
}
