import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { FileText, Plus, Upload, Wallet } from "lucide-react";
import { useCallback, useState } from "react";
import type { HoldingsResponse, QuoteRefreshView, TransactionListItem } from "@/api/generated";
import {
  getPerformanceOptions,
  getPerformanceQueryKey,
  listHoldingsOptions,
} from "@/api/generated/@tanstack/react-query.gen";
import { DataAgeBadge } from "@/components/DataAgeBadge";
import { EmptyState } from "@/components/EmptyState";
import { PageHeader } from "@/components/PageHeader";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Table } from "@/components/ui/table";
import { HoldingsTable } from "./HoldingsTable";
import { PerformanceSection } from "./PerformanceSection";
import { TransactionFormSheet, type TransactionFormValues } from "./TransactionFormSheet";
import { TransactionsSection, useTransactionList } from "./TransactionsSection";
import { isFiltered, type SearchUpdater, type TransactionSearch } from "./transactions";
import { anyHeldStale, useRefreshQuotesOnOpen } from "./useRefreshQuotesOnOpen";

const EMPTY_TEXT =
  "Import your history from DEGIRO or Interactive Brokers, or add a transaction by hand.";

function HoldingsSection({
  holdings,
  refreshed,
}: {
  holdings: HoldingsResponse | undefined;
  refreshed: QuoteRefreshView[] | undefined;
}) {
  const data = holdings;
  if (data === undefined) {
    // Undrawn (W15): the holdings could not load.
    return (
      <Table
        title="Holdings"
        titleSize="section"
        below={
          <div className="p-3">
            <Alert tone="error">Could not load holdings.</Alert>
          </div>
        }
      >
        <caption className="sr-only">Holdings per symbol, in euro</caption>
      </Table>
    );
  }
  return (
    <Table
      title="Holdings"
      titleSize="section"
      actions={<DataAgeBadge live asOf={data.prices_as_of} stale={anyHeldStale(refreshed, data)} />}
      toolbar={
        data.incomplete && (
          // Not in the design (WA-20); kept to explain a partial total, in the warning tone.
          <Alert tone="warning" className="w-full">
            A Symbol you hold has no price yet, so the value and unrealized gain cover only the
            Symbols with a price.
          </Alert>
        )
      }
      below={
        data.rows.length === 0 && (
          // Undrawn (W15): only transactions without a Symbol are recorded.
          <EmptyState compact headingLevel={3} title="Nothing held yet" />
        )
      }
    >
      <HoldingsTable rows={data.rows} totals={data.totals} />
    </Table>
  );
}

type FormTarget = { mode: "add" } | { mode: "edit"; tx: TransactionListItem };

/** A listed Transaction as the form's starting values. */
const valuesOf = (tx: TransactionListItem): TransactionFormValues => ({
  id: tx.id,
  type: tx.type,
  trade_date: tx.trade_date,
  symbol_id: tx.symbol_id,
  quantity: tx.quantity,
  price: tx.price,
  fees: tx.fees,
  amount: tx.amount,
});

type View = "loading" | "empty" | "data";

function HeaderMeta({ view, heldCount }: { view: View; heldCount: number | undefined }) {
  if (view === "loading") return <Skeleton className="h-3.5 w-[200px]" />;
  if (view === "empty") return <span>Nothing recorded yet</span>;
  // The transaction count is not shown (spec 14 G8: no list totals).
  if (heldCount === undefined) return null;
  return <span>{heldCount === 1 ? "1 symbol" : `${heldCount} symbols`}</span>;
}

function HeaderActions({ view, onAdd }: { view: View; onAdd: () => void }) {
  if (view === "loading") {
    return (
      <>
        <Skeleton className="h-9 w-[130px]" />
        <Skeleton className="h-9 w-[110px]" />
        <Skeleton className="h-9 w-[140px]" />
      </>
    );
  }
  if (view === "empty") return null;
  return (
    <>
      <Button variant="ghost" asChild>
        <Link to="/box3">
          <FileText aria-hidden="true" />
          Box 3 estimate
        </Link>
      </Button>
      <Button variant="outline" asChild>
        <Link to="/import">
          <Upload aria-hidden="true" />
          Import CSV
        </Link>
      </Button>
      <Button onClick={onAdd}>
        <Plus aria-hidden="true" />
        Add transaction
      </Button>
    </>
  );
}

/** D05 Empty: nothing recorded, so one card points to Import and Add transaction. */
function EmptyWallet({ onAdd }: { onAdd: () => void }) {
  return (
    <Card aria-label="No transactions yet" className="p-0">
      <EmptyState
        icon={Wallet}
        title="No transactions yet"
        description={EMPTY_TEXT}
        actions={
          <>
            <Button asChild>
              <Link to="/import">
                <Upload aria-hidden="true" />
                Import CSV
              </Link>
            </Button>
            <Button variant="outline" onClick={onAdd}>
              <Plus aria-hidden="true" />
              Add transaction
            </Button>
          </>
        }
      />
    </Card>
  );
}

/** D05 Loading: the performance slot, Holdings and Transactions as skeleton cards. */
function WalletLoading() {
  const bars = (widths: number[]) =>
    widths.map((w, i) => <Skeleton key={i} className="h-4" style={{ width: `${w}%` }} />);
  const card = (label: string, titleWidth: string, widths: number[]) => (
    <section
      aria-label={label}
      aria-busy="true"
      className="rounded-lg border border-border bg-card"
    >
      <div className="flex h-[52px] items-center border-b border-border px-3">
        <Skeleton className={`h-[18px] ${titleWidth}`} />
      </div>
      <div className="flex flex-col gap-[18px] px-3 py-4">{bars(widths)}</div>
    </section>
  );
  return (
    <>
      <section
        aria-label="Performance loading"
        aria-busy="true"
        className="flex h-44 flex-col gap-3.5 rounded-lg border border-border bg-card p-5"
      >
        <Skeleton className="h-4 w-40" />
        <Skeleton className="w-full flex-1" />
      </section>
      {card("Holdings loading", "w-[90px]", [34, 92, 96, 90, 88])}
      {card("Transactions loading", "w-[120px]", [94, 90, 96, 88, 92, 95, 89, 93])}
    </>
  );
}

/** D05: what you hold, what it cost and what it is worth. */
export function WalletPage({
  search = {},
  onSearchChange = () => {},
}: {
  search?: TransactionSearch;
  onSearchChange?: SearchUpdater;
}) {
  const [form, setForm] = useState<FormTarget | null>(null);
  const holdings = useQuery(listHoldingsOptions());
  const transactions = useTransactionList(search);
  // Asked for with the page (the Performance section shares it), so the quote refresh on open
  // refetches it even while the page still shows its skeletons.
  useQuery(getPerformanceOptions());
  const { refetch } = holdings;
  const queryClient = useQueryClient();
  // Today's performance point uses the Latest price, so a quote refresh reloads it too.
  const reload = useCallback(() => {
    void refetch();
    void queryClient.refetchQueries({ queryKey: getPerformanceQueryKey() });
  }, [refetch, queryClient]);
  const refreshed = useRefreshQuotesOnOpen(reload);
  const add = () => setForm({ mode: "add" });

  // Empty means nothing recorded: no holdings and no Transaction while nothing is filtered.
  const nothingListed =
    transactions.isSuccess && transactions.data.pages.every((p) => p.items.length === 0);
  let view: View = "data";
  if (holdings.isPending || transactions.isPending) view = "loading";
  else if (holdings.data?.rows.length === 0 && nothingListed && !isFiltered(search)) {
    view = "empty";
  }

  return (
    <>
      <PageHeader
        title="Wallet"
        meta={<HeaderMeta view={view} heldCount={holdings.data?.held_count} />}
        actions={<HeaderActions view={view} onAdd={add} />}
      />
      <div className="flex flex-col gap-6">
        {view === "loading" && <WalletLoading />}
        {view === "empty" && <EmptyWallet onAdd={add} />}
        {view === "data" && (
          <>
            <PerformanceSection onAdd={add} holdings={holdings.data} refreshed={refreshed} />
            <HoldingsSection holdings={holdings.data} refreshed={refreshed} />
            <TransactionsSection
              search={search}
              list={transactions}
              onSearchChange={onSearchChange}
              onEdit={(tx) => setForm({ mode: "edit", tx })}
            />
          </>
        )}
      </div>
      {form && (
        <TransactionFormSheet
          mode={form.mode}
          initialValues={form.mode === "edit" ? valuesOf(form.tx) : undefined}
          onClose={() => setForm(null)}
        />
      )}
    </>
  );
}
