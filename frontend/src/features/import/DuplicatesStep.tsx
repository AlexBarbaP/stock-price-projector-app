import { Link } from "@tanstack/react-router";
import { CheckCircle2 } from "lucide-react";
import type { ReactNode } from "react";
import type { ImportPreviewResponse } from "@/api/generated";
import { EmptyState } from "@/components/EmptyState";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Chip } from "./PreviewStep";
import { RowsTable } from "./RowsTable";
import { plural } from "./labels";

/** Step 4: the rows an earlier import already holds; confirm skips them. */
export function DuplicatesStep({
  preview,
  onUploadAnother,
  footer,
}: {
  preview: ImportPreviewResponse;
  onUploadAnother: () => void;
  footer: ReactNode;
}) {
  const { counts } = preview;
  const duplicates = preview.rows.filter((r) => r.status === "duplicate");
  const nothingNew = counts.new === 0;

  let body;
  if (nothingNew) {
    body = (
      <EmptyState
        icon={CheckCircle2}
        headingLevel={3}
        title="Nothing new to import"
        description={`All ${plural(counts.rows, "row", "rows")} in this file are already in your Wallet, so they will be skipped. Nothing will be added or changed.`}
        actions={
          <>
            <Button asChild>
              <Link to="/wallet">Go to Wallet</Link>
            </Button>
            <Button variant="outline" onClick={onUploadAnother}>
              Upload another file
            </Button>
          </>
        }
      />
    );
  } else if (duplicates.length === 0) {
    body = <EmptyState compact description="No row in this file was imported before." />;
  } else {
    body = (
      <>
        <Alert tone="info" title={`${plural(counts.duplicate, "row", "rows")} will be skipped`}>
          A row counts as a duplicate when its date, product, quantity, price and fees equal an
          imported transaction. Your Wallet is not changed by these rows.
        </Alert>
        <RowsTable
          rows={duplicates}
          title="Skipped rows"
          actions={<span className="text-small text-muted-foreground">Already in your Wallet</span>}
          last="imported-earlier"
          muted
        />
      </>
    );
  }

  return (
    <Card aria-labelledby="duplicates-heading">
      <CardHeader
        actions={
          <>
            <Chip n={counts.duplicate} label="skipped" />
            <Chip
              n={counts.new}
              label={nothingNew ? "new" : "still new"}
              variant={nothingNew ? "outline" : "info"}
            />
          </>
        }
      >
        <CardTitle id="duplicates-heading">Duplicates</CardTitle>
        {!nothingNew && (
          <CardDescription>
            Rows that match a transaction you imported earlier are skipped, so nothing is counted
            twice.
          </CardDescription>
        )}
      </CardHeader>
      <CardContent className="flex flex-col gap-4">{body}</CardContent>
      {footer}
    </Card>
  );
}
