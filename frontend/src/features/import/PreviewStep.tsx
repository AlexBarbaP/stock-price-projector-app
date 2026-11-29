import { AlertCircle } from "lucide-react";
import { useState, type ReactNode } from "react";
import type { ImportPreviewResponse } from "@/api/generated";
import { EmptyState } from "@/components/EmptyState";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { SegmentedControl } from "@/components/ui/segmented-control";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatInteger } from "@/lib/format";
import { RowsTable } from "./RowsTable";
import { plural } from "./labels";

type Filter = "all" | "new" | "duplicate";

/** A count chip with the number in bold: "<b>41</b> new". */
export function Chip({
  n,
  label,
  variant = "outline",
  icon,
}: {
  n: number;
  label: string;
  variant?: "outline" | "info" | "success" | "warning" | "error";
  icon?: ReactNode;
}) {
  return (
    <Badge size="chip" variant={variant}>
      {icon}
      <b>{formatInteger(n)}</b> {label}
    </Badge>
  );
}

function LinesTable({
  title,
  items,
  error = false,
}: {
  title: string;
  items: { line: number; reason: string; raw?: string | null }[];
  error?: boolean;
}) {
  if (items.length === 0) return null;
  return (
    <Table
      title={title}
      titleAs="h3"
      actions={
        <span className="text-small">
          {`${plural(items.length, "row", "rows")} · line numbers refer to your file`}
        </span>
      }
      tone={error ? "error" : "default"}
    >
      <TableHeader>
        <TableRow>
          <TableHead className="w-[90px]">Line</TableHead>
          <TableHead className="w-[300px]">Reason</TableHead>
          {error && <TableHead>Row as found in the file</TableHead>}
        </TableRow>
      </TableHeader>
      <TableBody>
        {items.map((i) => (
          <TableRow key={i.line}>
            <TableCell className="font-semibold">{`Line ${i.line}`}</TableCell>
            <TableCell>{i.reason}</TableCell>
            {error && (
              <TableCell className="max-w-[620px] truncate font-mono text-xs text-muted-foreground">
                {i.raw ?? "–"}
              </TableCell>
            )}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

/**
 * Step 2: the counts, the unreadable rows as found in the file, every parsed row with an All / New
 * / Duplicate filter, and the ignored lines (Grill Decision 18).
 */
export function PreviewStep({
  preview,
  onUploadFixed,
  footer,
}: {
  preview: ImportPreviewResponse;
  onUploadFixed: () => void;
  footer: ReactNode;
}) {
  const { counts } = preview;
  const [filter, setFilter] = useState<Filter>("all");
  const rows = filter === "all" ? preview.rows : preview.rows.filter((r) => r.status === filter);
  const unreadable = counts.errors > 0;
  return (
    <Card aria-labelledby="preview-heading">
      <CardHeader
        actions={
          <>
            <Chip n={counts.new} label="new" variant="info" />
            <Chip
              n={counts.duplicate}
              label={counts.duplicate === 1 ? "duplicate" : "duplicates"}
            />
            <Chip n={counts.ignored} label="ignored" />
            <Chip
              n={counts.errors}
              label="unreadable"
              variant={unreadable ? "error" : "outline"}
              icon={unreadable ? <AlertCircle aria-hidden="true" /> : undefined}
            />
          </>
        }
      >
        <CardTitle id="preview-heading">Preview</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {unreadable ? (
          <Alert
            tone="error"
            title={`${plural(counts.errors, "row", "rows")} could not be read`}
            action={
              <Button variant="outline" size="sm" className="bg-card" onClick={onUploadFixed}>
                Upload fixed file
              </Button>
            }
          >
            Fix the file and upload it again. Nothing is imported while any row is unreadable.
          </Alert>
        ) : (
          <Alert tone="success" title={`All ${plural(counts.rows, "row was", "rows were")} read`}>
            Compare these rows with your broker&apos;s own list before you continue. Nothing is
            saved yet.
          </Alert>
        )}
        <LinesTable title="Unreadable rows" items={preview.errors} error />
        <RowsTable
          rows={rows}
          title="Parsed rows"
          actions={
            <SegmentedControl<Filter>
              aria-label="Show rows"
              value={filter}
              onValueChange={setFilter}
              options={[
                { value: "all", label: `All ${formatInteger(counts.rows)}` },
                { value: "new", label: `New ${formatInteger(counts.new)}` },
                { value: "duplicate", label: `Duplicate ${formatInteger(counts.duplicate)}` },
              ]}
            />
          }
          empty={
            rows.length === 0 ? (
              <EmptyState compact description="No row in this file has this status." />
            ) : undefined
          }
        />
        <LinesTable title="Ignored rows" items={preview.ignored} />
      </CardContent>
      {footer}
    </Card>
  );
}
