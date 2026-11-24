import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import type { TransactionListItem } from "@/api/generated";
import { listTransactionsOptions } from "@/api/generated/@tanstack/react-query.gen";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { DeleteTransactionDialog } from "./DeleteTransactionDialog";
import { TransactionFilters } from "./TransactionFilters";
import { TransactionsTable } from "./TransactionsTable";
import type { SearchUpdater, TransactionSearch } from "./transactions";

const PAGE_SIZE = 25;

/**
 * D05: the Transactions list. Filters and the current page live in `search` (the URL).
 * `onEdit` opens the add/edit form (the Wallet passes it); without it Edit is disabled.
 */
export function TransactionsSection({
  search,
  onSearchChange,
  onEdit,
}: {
  search: TransactionSearch;
  onSearchChange: SearchUpdater;
  onEdit?: (tx: TransactionListItem) => void;
}) {
  const [deleting, setDeleting] = useState<TransactionListItem | null>(null);
  // eslint-disable-next-line @typescript-eslint/no-unused-vars -- `prev` is not a filter
  const { cursor, prev: _prev, ...filters } = search;
  const list = useQuery({
    ...listTransactionsOptions({ query: { ...filters, cursor, limit: PAGE_SIZE } }),
    placeholderData: keepPreviousData,
  });
  const isFiltered = Object.values(filters).some(Boolean);

  const changeFilters = (patch: TransactionSearch) =>
    onSearchChange((current) => ({ ...current, ...patch, cursor: undefined, prev: undefined }));
  const next = list.data?.next_cursor ?? undefined;
  // The stack of earlier cursors rides in the URL ("" is the first page), so a reload keeps it.
  const goNext = () => {
    if (!next) return;
    onSearchChange((current) => ({
      ...current,
      cursor: next,
      prev: [...(current.prev ?? []), current.cursor ?? ""],
    }));
  };
  const goPrevious = () =>
    onSearchChange((current) => {
      const stack = current.prev ?? [];
      const back = stack[stack.length - 1];
      return {
        ...current,
        cursor: back || undefined,
        prev: stack.length > 1 ? stack.slice(0, -1) : undefined,
      };
    });

  // Deleting the last row of a later page leaves it empty: step back instead of a dead end.
  const emptyLaterPage =
    list.isSuccess && !list.isPlaceholderData && list.data.items.length === 0 && !!cursor;
  useEffect(() => {
    if (emptyLaterPage) goPrevious();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [emptyLaterPage]);

  return (
    <section aria-labelledby="transactions-heading" className="mt-8">
      <h2 id="transactions-heading" className="mb-3 text-lg font-semibold">
        Transactions
      </h2>
      <TransactionFilters
        search={search}
        onChange={changeFilters}
        onClear={() =>
          changeFilters({
            symbol: undefined,
            type: undefined,
            source: undefined,
            from: undefined,
            to: undefined,
          })
        }
      />
      {list.isPending && <p className="text-sm text-muted-foreground">Loading transactions…</p>}
      {list.isError && (
        <p role="alert" className="text-sm text-destructive">
          Could not load transactions.
        </p>
      )}
      {list.isSuccess && list.data.items.length === 0 && (
        <Card>
          <CardContent>
            <p className="text-sm text-muted-foreground">
              {isFiltered ? "No transactions match these filters." : "No transactions yet."}
            </p>
          </CardContent>
        </Card>
      )}
      {list.isSuccess && list.data.items.length > 0 && (
        <>
          <TransactionsTable items={list.data.items} onEdit={onEdit} onDelete={setDeleting} />
          <nav aria-label="Transactions pages" className="mt-3 flex justify-end gap-2">
            <Button variant="outline" disabled={!cursor} onClick={goPrevious}>
              Previous
            </Button>
            <Button variant="outline" disabled={!next} onClick={goNext}>
              Next
            </Button>
          </nav>
        </>
      )}
      {deleting && (
        <DeleteTransactionDialog transaction={deleting} onClose={() => setDeleting(null)} />
      )}
    </section>
  );
}
