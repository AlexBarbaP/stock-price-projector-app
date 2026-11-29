import { keepPreviousData, useInfiniteQuery } from "@tanstack/react-query";
import { useState } from "react";
import type { TransactionListItem } from "@/api/generated";
import { listTransactionsInfiniteOptions } from "@/api/generated/@tanstack/react-query.gen";
import { EmptyState } from "@/components/EmptyState";
import { LoadMoreButton } from "@/components/LoadMoreButton";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Table } from "@/components/ui/table";
import { DeleteTransactionDialog } from "./DeleteTransactionDialog";
import { TransactionFilters } from "./TransactionFilters";
import { TransactionsHeader, TransactionsRows } from "./TransactionsTable";
import { isFiltered, NO_FILTERS, type SearchUpdater, type TransactionSearch } from "./transactions";

const PAGE_SIZE = 10;

/** The Transactions matching the filters, newest first, one page at a time ("Load more"). */
export function useTransactionList(search: TransactionSearch) {
  return useInfiniteQuery({
    ...listTransactionsInfiniteOptions({ query: { ...search, limit: PAGE_SIZE } }),
    initialPageParam: {} as { query?: { cursor?: string } } | string | null,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
    placeholderData: keepPreviousData,
  });
}

export type TransactionList = ReturnType<typeof useTransactionList>;

/**
 * D05 Transactions card: the title bar, the filter band, the rows and "Load more" (spec 14 G8:
 * no pager or count). The filters live in `search` (the URL). `onEdit` opens the add/edit sheet.
 */
export function TransactionsSection({
  search,
  list,
  onSearchChange,
  onEdit,
}: {
  search: TransactionSearch;
  list: TransactionList;
  onSearchChange: SearchUpdater;
  onEdit?: (tx: TransactionListItem) => void;
}) {
  const [deleting, setDeleting] = useState<TransactionListItem | null>(null);
  const changeFilters = (patch: TransactionSearch) =>
    onSearchChange((current) => ({ ...current, ...patch }));
  const clear = () => changeFilters(NO_FILTERS);
  const items = list.data?.pages.flatMap((page) => page.items) ?? [];
  const noMatch = list.isSuccess && items.length === 0;

  return (
    <>
      <Table
        title="Transactions"
        titleSize="section"
        toolbar={<TransactionFilters search={search} onChange={changeFilters} onClear={clear} />}
        below={<Below list={list} noMatch={noMatch && isFiltered(search)} onClear={clear} />}
      >
        <caption className="sr-only">Transactions, newest first</caption>
        <TransactionsHeader />
        <TransactionsRows items={items} onEdit={onEdit} onDelete={setDeleting} />
      </Table>
      {deleting && (
        <DeleteTransactionDialog transaction={deleting} onClose={() => setDeleting(null)} />
      )}
    </>
  );
}

function Below({
  list,
  noMatch,
  onClear,
}: {
  list: TransactionList;
  noMatch: boolean;
  onClear: () => void;
}) {
  if (list.isError) {
    // Undrawn (W15): the list could not load.
    return (
      <div className="p-3">
        <Alert tone="error">Could not load transactions.</Alert>
      </div>
    );
  }
  if (noMatch) {
    return (
      <EmptyState
        compact
        description="No transactions match these filters."
        actions={
          <Button variant="outline" size="sm" onClick={onClear}>
            Clear filters
          </Button>
        }
      />
    );
  }
  if (!list.hasNextPage) return null;
  return (
    <LoadMoreButton
      className="border-t border-border p-3"
      loading={list.isFetchingNextPage}
      onClick={() => void list.fetchNextPage()}
    />
  );
}
