import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Info } from "lucide-react";
import type {
  ImportConfirmed,
  ImportNotConfirmableProblem,
  ImportPreviewResponse,
} from "@/api/generated";
import { confirmImportMutation } from "@/api/generated/@tanstack/react-query.gen";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableFooter,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { refreshLedgerViews } from "@/features/wallet/ledgerViews";
import { formatInteger } from "@/lib/format";
import { problemDetail } from "@/lib/problem";
import { RowsTable } from "./RowsTable";
import { ProductName, StepFooter } from "./StepFooter";
import { isGone, plural } from "./labels";

const isRefusal = (e: unknown): e is ImportNotConfirmableProblem =>
  (e as { type?: unknown } | null)?.type === "import-not-confirmable";

/** A refused confirm (no design; built as an error alert, W15): nothing written, import kept. */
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
    <div className="flex flex-col gap-3">
      <Alert tone="error" title="Nothing was written. The import is kept.">
        <ul className="list-disc pl-5">
          {error.reasons.map((r) => (
            <li key={r}>{r}</li>
          ))}
        </ul>
      </Alert>
      {refused.length > 0 && <RowsTable rows={refused} title="Rows refused" last="none" />}
    </div>
  );
}

function ProductSummary({ preview }: { preview: ImportPreviewResponse }) {
  const { counts } = preview;
  // Rows without a product (an account fee) are in the Total but in no product row: the API counts them.
  const hasCosts = counts.without_product_new + counts.without_product_duplicate > 0;
  return (
    <Table aria-label="New and skipped rows per product">
      <TableHeader>
        <TableRow>
          <TableHead>Product</TableHead>
          <TableHead>Listing</TableHead>
          <TableHead align="right">New</TableHead>
          <TableHead align="right">Skipped</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {preview.products.map((p) => (
          <TableRow key={p.key}>
            <TableCell className="py-1">
              <ProductName name={p.name} isin={p.isin} />
            </TableCell>
            <TableCell>
              {p.listing ? (
                <>
                  {`${p.listing.exchange_name} · `}
                  <span className="font-mono">{p.listing.ticker}</span>
                </>
              ) : (
                "–"
              )}
            </TableCell>
            <TableCell align="right">{formatInteger(p.new_count)}</TableCell>
            <TableCell align="right">{formatInteger(p.duplicate_count)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
      {hasCosts && (
        <TableBody>
          <TableRow>
            <TableCell className="py-1">Account costs (no product)</TableCell>
            <TableCell>–</TableCell>
            <TableCell align="right">{formatInteger(counts.without_product_new)}</TableCell>
            <TableCell align="right">{formatInteger(counts.without_product_duplicate)}</TableCell>
          </TableRow>
        </TableBody>
      )}
      <TableFooter>
        <TableRow>
          <TableCell>Total</TableCell>
          <TableCell />
          <TableCell align="right">{formatInteger(preview.counts.new)}</TableCell>
          <TableCell align="right">{formatInteger(preview.counts.duplicate)}</TableCell>
        </TableRow>
      </TableFooter>
    </Table>
  );
}

/** Step 5: the summary from the API, per product, and Confirm import in the step footer. */
export function ConfirmStep({
  preview,
  onBack,
  onDone,
  onGone,
}: {
  preview: ImportPreviewResponse;
  onBack: () => void;
  onDone: (result: ImportConfirmed) => void;
  onGone: () => void;
}) {
  const queryClient = useQueryClient();
  const confirm = useMutation({
    ...confirmImportMutation(),
    onSuccess: (result) => {
      onDone(result);
      void refreshLedgerViews(queryClient);
    },
    onError: (error) => {
      if (isGone(error)) onGone();
    },
  });
  const run = () => confirm.mutate({ path: { import_id: preview.id } });
  const { counts } = preview;

  return (
    <Card aria-labelledby="confirm-heading">
      <CardHeader>
        <CardTitle id="confirm-heading">Confirm import</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <div>
          <p className="text-section-title">
            {`${plural(counts.new, "new transaction", "new transactions")} will be added.`}
          </p>
          <p className="text-[16px] leading-6 text-muted-foreground">
            {`${plural(counts.duplicate, "duplicate", "duplicates")} will be skipped.`}
          </p>
        </div>
        <ProductSummary preview={preview} />
        <p className="flex items-center gap-2 text-small text-muted-foreground">
          <Info aria-hidden="true" className="size-4" />
          The import is all or nothing: if saving fails, no transaction is added.
        </p>
        {confirm.isError &&
          !isGone(confirm.error) &&
          (isRefusal(confirm.error) ? (
            <Refusal error={confirm.error} preview={preview} />
          ) : (
            <Alert
              tone="error"
              title="Nothing was written."
              action={
                <Button variant="outline" size="sm" className="bg-card" onClick={run}>
                  Try again
                </Button>
              }
            >
              {problemDetail(confirm.error)}
            </Alert>
          ))}
      </CardContent>
      <StepFooter
        onBack={onBack}
        action={
          <Button onClick={run} disabled={!preview.can_confirm || confirm.isPending}>
            Confirm import
          </Button>
        }
      />
    </Card>
  );
}
