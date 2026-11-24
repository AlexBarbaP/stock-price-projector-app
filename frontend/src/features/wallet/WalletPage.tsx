import { useMutation, useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useEffect } from "react";
import type { HoldingsResponse } from "@/api/generated";
import {
  listHoldingsOptions,
  refreshAllQuotesMutation,
} from "@/api/generated/@tanstack/react-query.gen";
import { DataAgeBadge } from "@/components/DataAgeBadge";
import { Card, CardContent } from "@/components/ui/card";
import { PageHeader } from "@/features/shell/PageHeader";
import { HoldingsTable } from "./HoldingsTable";
import { TransactionsSection } from "./TransactionsSection";
import type { TransactionSearch } from "./transactions";

/** The age the API gave the row whose price is the oldest one (`prices_as_of`). */
function oldestPriceAge(holdings: HoldingsResponse): number | null {
  const row = holdings.rows.find((r) => r.price_as_of === holdings.prices_as_of);
  return row?.data_age_seconds ?? null;
}

function HoldingsSection({ holdings }: { holdings: HoldingsResponse }) {
  return (
    <section aria-labelledby="holdings-heading">
      <div className="mb-3 flex items-center justify-between gap-4">
        <h2 id="holdings-heading" className="text-lg font-semibold">
          Holdings
        </h2>
        <DataAgeBadge
          live
          asOf={holdings.prices_as_of}
          dataAge={oldestPriceAge(holdings)}
          stale={false}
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
            <p className="mb-3 text-sm text-amber-900">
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

/** D05: what you hold, what it cost and what it is worth. */
export function WalletPage({
  search = {},
  onSearchChange = () => {},
}: {
  search?: TransactionSearch;
  onSearchChange?: (next: TransactionSearch) => void;
}) {
  const holdings = useQuery(listHoldingsOptions());
  const { refetch } = holdings;
  const { mutate: refresh } = useMutation({
    ...refreshAllQuotesMutation(),
    onSuccess: () => void refetch(),
  });
  // Opening the Wallet refreshes every quote; the API skips providers inside the minimum interval.
  useEffect(() => refresh({}), [refresh]);

  return (
    <>
      <PageHeader
        title="Wallet"
        description="What you hold, what it cost and what it is worth."
        actions={
          <Link to="/symbols" className="text-sm text-primary underline-offset-4 hover:underline">
            Manage symbols
          </Link>
        }
      />
      {/* Empty slot for the performance chart (ticket 06) and the Box 3 link (ticket 07). */}
      <div data-slot="wallet-extras" />
      {holdings.isPending && <p className="text-sm text-muted-foreground">Loading holdings…</p>}
      {holdings.isError && (
        <p role="alert" className="text-sm text-destructive">
          Could not load holdings.
        </p>
      )}
      {holdings.isSuccess && <HoldingsSection holdings={holdings.data} />}
      {/* Ticket 10 passes onEdit here to open the add/edit sheet. */}
      <TransactionsSection search={search} onSearchChange={onSearchChange} />
    </>
  );
}
