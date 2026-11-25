import type { ImportPreviewResponse } from "@/api/generated";
import { RowsTable } from "./RowsTable";

/** Step 4: the rows an earlier import already holds; confirm skips them. */
export function DuplicatesStep({ preview }: { preview: ImportPreviewResponse }) {
  const duplicates = preview.rows.filter((r) => r.status === "duplicate");
  return (
    <section aria-labelledby="duplicates-heading" className="space-y-4">
      <h2 id="duplicates-heading" className="text-lg font-semibold">
        Duplicates
      </h2>
      {preview.counts.new === 0 && <p className="font-medium">Nothing new to import</p>}
      {duplicates.length === 0 ? (
        <p className="text-sm text-muted-foreground">No row was imported before.</p>
      ) : (
        <>
          <p className="text-sm text-muted-foreground">
            These rows were imported earlier and will be skipped.
          </p>
          <RowsTable rows={duplicates} label="Skipped rows" withStatus={false} />
        </>
      )}
    </section>
  );
}
