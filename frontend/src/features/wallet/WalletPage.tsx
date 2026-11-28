import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useCallback, useState } from "react";
import type { HoldingsResponse, QuoteRefreshView, TransactionListItem } from "@/api/generated";
import {
  getPerformanceQueryKey,
  listHoldingsOptions,
} from "@/api/generated/@tanstack/react-query.gen";
import { DataAgeBadge } from "@/components/DataAgeBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { PageHeader } from "@/features/shell/PageHeader";
import { HoldingsTable } from "./HoldingsTable";
import { PerformanceSection } from "./PerformanceSection";
import { TransactionFormSheet, type TransactionFormValues } from "./TransactionFormSheet";
import { TransactionsSection } from "./TransactionsSection";
import type { SearchUpdater, TransactionSearch } from "./transactions";
import { anyHeldStale, useRefreshQuotesOnOpen } from "./useRefreshQuotesOnOpen";

function HoldingsSection({
  holdings,
  refreshed,
}: {
  holdings: HoldingsResponse;
  refreshed: QuoteRefreshView[] | undefined;
}) {
  return (
    <section aria-labelledby="holdings-heading">
      <div className="mb-3 flex items-center justify-between gap-4">
        <h2 id="holdings-heading" className="text-lg font-semibold">
          Holdings
        </h2>
        <DataAgeBadge
          live
          asOf={holdings.prices_as_of}
          dataAge={holdings.data_age_seconds}
          stale={anyHeldStale(refreshed, holdings)}
        />
      </div>
      {holdings.rows.length === 0 ? (
        <Card>
          <CardContent>
            <p className="text-sm text-muted-foreground">
              Import your history from DEGIRO or Interactive Brokers, or add a transaction by hand.
            </p>
          </CardContent>
        </Card>
      ) : (
        <>
          {holdings.incomplete && (
            <p className="mb-3 text-sm text-status-warning-text">
              A Symbol you hold has no price yet, so the value and unrealized gain cover only the
              Symbols with a price.
            </p>
          )}
          <HoldingsTable rows={holdings.rows} totals={holdings.totals} />
        </>
      )}
    </section>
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
  const { refetch } = holdings;
  const queryClient = useQueryClient();
  // Today's performance point uses the Latest price, so a quote refresh reloads it too.
  const reload = useCallback(() => {
    void refetch();
    void queryClient.refetchQueries({ queryKey: getPerformanceQueryKey() });
  }, [refetch, queryClient]);
  const refreshed = useRefreshQuotesOnOpen(reload);

  return (
    <>
      <PageHeader
        title="Wallet"
        description="What you hold, what it cost and what it is worth."
        actions={
          <div className="flex items-center gap-4">
            <Link to="/box3" className="text-sm text-primary underline-offset-4 hover:underline">
              Box 3 estimate
            </Link>
            <Link to="/symbols" className="text-sm text-primary underline-offset-4 hover:underline">
              Manage symbols
            </Link>
            <Button onClick={() => setForm({ mode: "add" })}>Add transaction</Button>
          </div>
        }
      />
      <PerformanceSection
        onAdd={() => setForm({ mode: "add" })}
        holdings={holdings.data}
        refreshed={refreshed}
      />
      {holdings.isPending && <p className="text-sm text-muted-foreground">Loading holdings…</p>}
      {holdings.isError && (
        <p role="alert" className="text-sm text-destructive">
          Could not load holdings.
        </p>
      )}
      {holdings.isSuccess && <HoldingsSection holdings={holdings.data} refreshed={refreshed} />}
      <TransactionsSection
        search={search}
        onSearchChange={onSearchChange}
        onEdit={(tx) => setForm({ mode: "edit", tx })}
      />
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
