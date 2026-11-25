import type { ImportPreviewResponse } from "@/api/generated";
import { Badge } from "@/components/ui/badge";
import { RowsTable } from "./RowsTable";

function Chip({ children }: { children: string }) {
  return <Badge variant="outline">{children}</Badge>;
}

function LineList({ title, items }: { title: string; items: { line: number; reason: string }[] }) {
  if (items.length === 0) return null;
  return (
    <div>
      <h3 className="mb-1 text-sm font-semibold">{title}</h3>
      <ul className="space-y-1 text-sm">
        {items.map((i) => (
          <li key={i.line}>{`Line ${i.line}: ${i.reason}`}</li>
        ))}
      </ul>
    </div>
  );
}

/** Step 2: every parsed row and every unreadable one, so the owner can compare with the broker. */
export function PreviewStep({ preview }: { preview: ImportPreviewResponse }) {
  const { counts } = preview;
  return (
    <section aria-labelledby="preview-heading" className="space-y-4">
      <h2 id="preview-heading" className="text-lg font-semibold">
        Preview
      </h2>
      <div className="flex flex-wrap gap-2">
        <Chip>{`${counts.new} new`}</Chip>
        <Chip>{`${counts.duplicate} ${counts.duplicate === 1 ? "duplicate" : "duplicates"}`}</Chip>
        <Chip>{`${counts.ignored} ignored`}</Chip>
        <Chip>{`${counts.errors} unreadable`}</Chip>
      </div>
      <RowsTable rows={preview.rows} label="Parsed rows" />
      <LineList title="Ignored rows" items={preview.ignored} />
      <LineList title="Unreadable rows" items={preview.errors} />
      {counts.errors > 0 && (
        <div role="alert" className="rounded-md border border-destructive p-3 text-sm">
          {preview.reasons.map((r) => (
            <p key={r}>{r}</p>
          ))}
          <p>Fix the file and upload it again. Nothing is imported while any row is unreadable.</p>
        </div>
      )}
    </section>
  );
}
