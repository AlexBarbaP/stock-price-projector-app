import { useInfiniteQuery, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "@tanstack/react-router";
import {
  recordWithdrawalSale,
  type PlanHistoryItem,
  type PlanMonthResponse,
  type PlanResponse,
  type SuggestedSaleResponse,
} from "@/api/generated";
import {
  getWithdrawalPlanOptions,
  listWithdrawalPlanHistoryInfiniteOptions,
} from "@/api/generated/@tanstack/react-query.gen";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { PageHeader } from "@/features/shell/PageHeader";
import { ValuationLabelBadge } from "@/features/valuation/ValuationLabelBadge";
import { ADVICE_NOTICE } from "@/features/valuation/labels";
import { invalidateOperations } from "@/features/wallet/ledgerViews";
import { TransactionFormSheet, type TransactionBody } from "@/features/wallet/TransactionFormSheet";
import { useAllSymbols } from "@/features/wallet/useAllSymbols";
import {
  formatInstantDate,
  formatMoney,
  formatMultiplier,
  formatPrice,
  formatShares,
} from "@/lib/format";
import { NOTHING_TO_SELL_TEXT, SKIP_TEXT, TRIGGER_TEXT, monthName } from "./text";

type Names = (symbolId: string) => string;
type OnRecord = (sale: SuggestedSaleResponse) => void;

/** Today as the date input's value (the owner's local day); the owner corrects it to the fill. */
function todayInput(): string {
  const d = new Date();
  const two = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`;
}

const SETTINGS = { to: "/settings", search: { section: "withdrawal" } } as const;

function Advice() {
  return <p className="mt-6 text-sm text-muted-foreground">{ADVICE_NOTICE}</p>;
}

function Progress({ plan }: { plan: PlanResponse }) {
  const s = plan.summary;
  if (!s) return null;
  return (
    <section aria-labelledby="progress-heading" className="mb-6">
      <Card>
        <CardContent>
          <h2 id="progress-heading" className="text-lg font-semibold">
            Progress
          </h2>
          <p className="mt-1 text-xl font-semibold tabular-nums">
            Withdrawn {formatMoney(s.withdrawn_so_far)} of {formatMoney(s.target)} ({plan.year})
          </p>
          {s.progress !== null && (
            <progress
              aria-label="Progress towards the yearly target"
              className="mt-2 h-2 w-full"
              max={1}
              value={Number(s.progress)}
            />
          )}
          <dl className="mt-2 grid grid-cols-2 gap-x-6 text-sm">
            <dt>Projected year-end</dt>
            <dd className="tabular-nums">{formatMoney(s.projected_year_end)}</dd>
            <dt>Shortfall</dt>
            <dd className="tabular-nums">{formatMoney(s.shortfall)}</dd>
          </dl>
          <p className="mt-2 text-sm text-muted-foreground">
            Soft target: a shortfall is spread over the remaining months, never forced.
          </p>
        </CardContent>
      </Card>
    </section>
  );
}

function Sales({
  month,
  names,
  onRecord,
}: {
  month: PlanMonthResponse;
  names: Names;
  onRecord: OnRecord;
}) {
  return (
    <>
      {month.sales.map((sale) => (
        <div key={sale.symbol_id}>
          <span className="font-medium">{names(sale.symbol_id)}</span>{" "}
          <span className="tabular-nums">
            {formatShares(sale.shares)} shares, limit {formatPrice(sale.limit_price)} (
            {formatMoney(sale.amount)})
          </span>{" "}
          <Button
            variant="outline"
            aria-label={`Record sale of ${names(sale.symbol_id)}`}
            onClick={() => onRecord(sale)}
          >
            Record sale
          </Button>
        </div>
      ))}
      {month.skipped.map((skip) => (
        <div key={skip.symbol_id} className="text-muted-foreground">
          <span>{names(skip.symbol_id)}</span> <span>Skipped: {SKIP_TEXT[skip.reason]}</span>
        </div>
      ))}
      {month.nothing_to_sell && (
        <div>
          <div className="font-medium">Nothing to sell this month</div>
          <div className="text-muted-foreground">{NOTHING_TO_SELL_TEXT[month.nothing_to_sell]}</div>
        </div>
      )}
    </>
  );
}

function MonthRow({
  month,
  plan,
  names,
  onRecord,
}: {
  month: PlanMonthResponse;
  plan: PlanResponse;
  names: Names;
  onRecord: OnRecord;
}) {
  const past = month.kind === "past";
  const current = month.kind === "current";
  return (
    <tr
      aria-current={current ? "date" : undefined}
      className={`border-b align-top ${current ? "bg-muted font-medium" : ""}`}
    >
      <th scope="row" className="py-2 pr-3 text-left">
        {monthName(month.month)}
        {current && <span className="ml-2 text-xs">This month</span>}
      </th>
      {past ? (
        <>
          <td className="py-2 pr-3" />
          <td className="py-2 pr-3 text-right tabular-nums">{formatMoney(month.withdrawn)}</td>
          <td className="py-2 text-muted-foreground">Withdrawn</td>
        </>
      ) : (
        <>
          <td className="py-2 pr-3">
            {plan.portfolio_label && <ValuationLabelBadge label={plan.portfolio_label} />}{" "}
            {plan.multiplier && (
              <span className="tabular-nums">{formatMultiplier(plan.multiplier)}</span>
            )}
          </td>
          <td className="py-2 pr-3 text-right tabular-nums">
            {month.amount !== null ? formatMoney(month.amount) : "—"}
            {current && (
              <div className="text-xs font-normal text-muted-foreground">
                Withdrawn {formatMoney(month.withdrawn)}
                {month.still_to_sell !== null &&
                  `, still to sell ${formatMoney(month.still_to_sell)}`}
              </div>
            )}
          </td>
          <td className="py-2">
            <Sales month={month} names={names} onRecord={onRecord} />
          </td>
        </>
      )}
    </tr>
  );
}

function MonthTable({
  plan,
  names,
  onRecord,
}: {
  plan: PlanResponse;
  names: Names;
  onRecord: OnRecord;
}) {
  return (
    <table className="w-full text-sm" aria-label={`Monthly plan ${plan.year}`}>
      <thead>
        <tr className="border-b text-left">
          <th className="py-1 pr-3">Month</th>
          <th className="py-1 pr-3">Portfolio label</th>
          <th className="py-1 pr-3 text-right">Suggested amount</th>
          <th className="py-1">Sales</th>
        </tr>
      </thead>
      <tbody>
        {(plan.months ?? []).map((m) => (
          <MonthRow key={m.month} month={m} plan={plan} names={names} onRecord={onRecord} />
        ))}
      </tbody>
    </table>
  );
}

function HistoryEntry({ item }: { item: PlanHistoryItem }) {
  return (
    <li className="border-b py-2 text-sm">
      <span className="font-medium">{formatInstantDate(item.created_at)}</span>
      {" — "}
      {TRIGGER_TEXT[item.trigger]}
      <span className="text-muted-foreground tabular-nums">
        {" "}
        · target {formatMoney(item.target)} · projected year-end{" "}
        {formatMoney(item.projected_year_end)}
      </span>
      {item.portfolio_label && (
        <span className="ml-2">
          <ValuationLabelBadge label={item.portfolio_label} />
          {item.multiplier && (
            <span className="ml-1 tabular-nums">{formatMultiplier(item.multiplier)}</span>
          )}
        </span>
      )}
    </li>
  );
}

function History() {
  const query = useInfiniteQuery({
    ...listWithdrawalPlanHistoryInfiniteOptions(),
    // An empty page param (not null): the generated client treats null as an object.
    initialPageParam: {} as { query?: { cursor?: string } } | string | null,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  });
  const items = query.data?.pages.flatMap((page) => page.items) ?? [];
  return (
    <section aria-labelledby="history-heading" className="mt-6">
      <Card>
        <CardContent>
          <h2 id="history-heading" className="mb-2 text-lg font-semibold">
            Plan history
          </h2>
          {query.isError && (
            <p role="alert" className="text-sm text-destructive">
              Could not load the plan history.
            </p>
          )}
          {query.isSuccess && items.length === 0 && (
            <p className="text-sm text-muted-foreground">No earlier plans this year.</p>
          )}
          <ol>
            {items.map((item) => (
              <HistoryEntry key={item.snapshot_id} item={item} />
            ))}
          </ol>
          {query.hasNextPage && (
            <Button
              variant="outline"
              className="mt-3"
              disabled={query.isFetchingNextPage}
              onClick={() => void query.fetchNextPage()}
            >
              Load more
            </Button>
          )}
        </CardContent>
      </Card>
    </section>
  );
}

function NoTarget() {
  return (
    <Card>
      <CardContent>
        <p className="font-medium">Set a yearly withdrawal target to get a plan.</p>
        <p className="mt-2 text-sm">
          <Link {...SETTINGS} className="text-primary underline">
            Set a target in Settings
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}

/** D09: the Withdrawal plan. Every figure comes from the API; nothing is worked out here. */
export function WithdrawalPlanPage() {
  const query = useQuery(getWithdrawalPlanOptions());
  const symbols = useAllSymbols();
  const names: Names = (id) => {
    const s = symbols.find((x) => x.id === id);
    return s ? s.name : id;
  };
  const plan = query.data;
  const queryClient = useQueryClient();
  const [selling, setSelling] = useState<SuggestedSaleResponse | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  function startRecording(sale: SuggestedSaleResponse) {
    setNotice(null);
    setSelling(sale);
  }

  async function submit(body: TransactionBody) {
    if (body.type !== "sell") return;
    const { data } = await recordWithdrawalSale({
      body: {
        symbol_id: body.symbol_id,
        trade_date: body.trade_date,
        quantity: body.quantity,
        price: body.price,
        fees: body.fees,
      },
      throwOnError: true,
    });
    setNotice(
      data.plan_pending
        ? "Sale recorded. The plan will update shortly."
        : "Sale recorded. Plan updated.",
    );
    await invalidateOperations(queryClient, ["getWithdrawalPlan", "listWithdrawalPlanHistory"]);
  }

  return (
    <>
      <PageHeader
        title="Withdrawal plan"
        description="What to sell each month to reach your yearly target."
      />
      {query.isPending && <p className="text-sm text-muted-foreground">Loading plan…</p>}
      {query.isError && (
        <p role="alert" className="text-sm text-destructive">
          Could not load the plan.
        </p>
      )}
      {notice && (
        <p role="status" className="mb-4 rounded-md border bg-card p-3 text-sm">
          {notice}
        </p>
      )}
      {plan?.status === "no-target" && <NoTarget />}
      {plan?.status === "ok" && (
        <>
          <Progress plan={plan} />
          <MonthTable plan={plan} names={names} onRecord={startRecording} />
          <History />
        </>
      )}
      {selling && (
        <TransactionFormSheet
          mode="add"
          lockedType="sell"
          initialValues={{
            type: "sell",
            symbol_id: selling.symbol_id,
            quantity: selling.shares,
            price: selling.limit_price,
            trade_date: todayInput(),
          }}
          onSubmit={submit}
          onClose={() => setSelling(null)}
        />
      )}
      <Advice />
    </>
  );
}
