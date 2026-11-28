import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import type { ImportNotConfirmableProblem, ImportPreviewResponse } from "@/api/generated";
import { confirmImportMutation } from "@/api/generated/@tanstack/react-query.gen";
import { Button } from "@/components/ui/button";
import { refreshLedgerViews } from "@/features/wallet/ledgerViews";
import { problemDetail } from "@/lib/problem";
import { RowsTable } from "./RowsTable";
import { isGone, plural } from "./labels";

const isRefusal = (e: unknown): e is ImportNotConfirmableProblem =>
  (e as { type?: unknown } | null)?.type === "import-not-confirmable";

function Refusal({
  error,
  preview,
}: {
  error: ImportNotConfirmableProblem;
  preview: ImportPreviewResponse;
}) {
  // `rows` are 1-based positions in the preview's rows, not file lines.
  const refused = error.rows.flatMap((n) => preview.rows[n - 1] ?? []);
  return (
    <div role="alert" className="space-y-2 rounded-md border border-destructive p-3 text-sm">
      <p className="font-medium">Nothing was written. The import is kept.</p>
      <ul className="list-disc pl-5">
        {error.reasons.map((r) => (
          <li key={r}>{r}</li>
        ))}
      </ul>
      {refused.length > 0 && <RowsTable rows={refused} label="Rows refused" withStatus={false} />}
    </div>
  );
}

/** Step 5: the summary from the API, the confirm button and the success frame. */
export function ConfirmStep({
  preview,
  onDone,
  onGone,
}: {
  preview: ImportPreviewResponse;
  onDone: () => void;
  onGone: () => void;
}) {
  const queryClient = useQueryClient();
  const confirm = useMutation({
    ...confirmImportMutation(),
    onSuccess: () => {
      onDone();
      void refreshLedgerViews(queryClient);
    },
    onError: (error) => {
      if (isGone(error)) onGone();
    },
  });
  const run = () => confirm.mutate({ path: { import_id: preview.id } });
  const { counts } = preview;

  if (confirm.isSuccess) {
    const { written, skipped } = confirm.data;
    return (
      <section aria-labelledby="done-heading" role="status" className="space-y-3">
        <h2 id="done-heading" className="text-lg font-semibold">
          {written === 0 ? "Nothing new to import" : "Import complete"}
        </h2>
        {written === 0 && <p className="text-sm">Import complete.</p>}
        <p className="text-sm">
          {`${plural(written, "transaction", "transactions")} added, ${skipped} skipped.`}
        </p>
        <Button asChild>
          <Link to="/wallet">Go to Wallet</Link>
        </Button>
      </section>
    );
  }

  const nothingNew = counts.new === 0;
  return (
    <section aria-labelledby="confirm-heading" className="space-y-4">
      <h2 id="confirm-heading" className="text-lg font-semibold">
        Confirm
      </h2>
      <p className="text-sm">
        {`${plural(counts.new, "new transaction", "new transactions")} will be added. ${plural(counts.duplicate, "duplicate", "duplicates")} will be skipped.`}
      </p>
      {!preview.can_confirm &&
        preview.reasons.map((r) => (
          <p key={r} className="text-sm">
            {r}
          </p>
        ))}
      {confirm.isError &&
        (isRefusal(confirm.error) ? (
          <Refusal error={confirm.error} preview={preview} />
        ) : (
          <div role="alert" className="space-y-2 rounded-md border border-destructive p-3 text-sm">
            <p>{problemDetail(confirm.error)}</p>
            <Button variant="outline" onClick={run}>
              Try again
            </Button>
          </div>
        ))}
      <Button onClick={run} disabled={!preview.can_confirm || confirm.isPending}>
        {nothingNew ? "Finish" : "Confirm import"}
      </Button>
    </section>
  );
}
