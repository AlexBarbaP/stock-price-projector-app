import { FileText, Upload } from "lucide-react";
import { useRef, useState, type DragEvent, type ReactNode } from "react";
import type { ImportPreviewResponse, UnrecognisedFormatProblem } from "@/api/generated";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert } from "@/components/ui/alert";
import { formatFileSize, formatInteger } from "@/lib/format";
import { problemDetail } from "@/lib/problem";
import { cn } from "@/lib/utils";
import { SUPPORTED_EXPORTS, formatLabels, joinAnd, problemStatus } from "./labels";

export type ChosenFile = { name: string; size: number };

const isUnrecognised = (e: unknown): e is UnrecognisedFormatProblem =>
  (e as { type?: unknown } | null)?.type === "unrecognised-format";

/** The upload error alert: the title says nothing was imported; the body says why. */
function UploadError({ error, file }: { error: unknown; file: ChosenFile | null }) {
  const status = problemStatus(error);
  if (status === 413) {
    return (
      <Alert tone="error" title="The file is too large. Nothing was imported.">
        The limit is 5 MB. Export a shorter period and upload that file.
      </Alert>
    );
  }
  if (status !== 422) {
    return (
      <Alert tone="error" title="The file could not be uploaded. Nothing was imported.">
        {problemDetail(error)}
      </Alert>
    );
  }
  const name = file?.name ?? "This file";
  const closest = isUnrecognised(error) ? error.closest_format : null;
  const missing = isUnrecognised(error) ? error.missing_columns : [];
  const why =
    closest && missing.length > 0
      ? `${name} does not match a supported export: the ${missing.length === 1 ? "column" : "columns"} ${joinAnd(missing)} of a ${formatLabels[closest]} export ${missing.length === 1 ? "was" : "were"} not found in the header row.`
      : `${name} does not match a supported export.`;
  return (
    <Alert tone="error" title="Unrecognised file format. Nothing was imported.">
      {`${why} Export the transactions list from your broker and upload that file.`}
    </Alert>
  );
}

function SupportedExports({ detected }: { detected: ImportPreviewResponse | undefined }) {
  return (
    <Card aria-labelledby="supported-heading" className="col-span-12 lg:col-span-4">
      <CardHeader>
        <CardTitle id="supported-heading">Supported exports</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <ul className="flex flex-col gap-3">
          {SUPPORTED_EXPORTS.map((f) => {
            const match = detected?.format === f.format;
            return (
              <li
                key={f.format}
                data-detected={match ? "true" : undefined}
                className={cn(
                  "flex flex-col gap-1 rounded-md border border-border p-3",
                  match && "border-status-success-border bg-status-success-subtle",
                )}
              >
                <b className="text-body-strong">{f.title}</b>
                <code className="font-mono text-[11px] leading-4 text-muted-foreground">
                  {f.columns}
                </code>
              </li>
            );
          })}
        </ul>
        <p className="text-small text-muted-foreground">
          Only EUR products can be imported. Rows you have imported before are skipped.
        </p>
      </CardContent>
    </Card>
  );
}

/**
 * Step 1: the "Upload a file" card with its drop zone (idle, reading, detected or refused) and the
 * "Supported exports" card. The file is read here and sent as text by the page.
 */
export function UploadStep({
  detected,
  file,
  pending,
  error,
  onFile,
  footer,
}: {
  detected: ImportPreviewResponse | undefined;
  file: ChosenFile | null;
  pending: boolean;
  error: unknown;
  onFile: (file: File) => void;
  footer: ReactNode;
}) {
  const [dragging, setDragging] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const choose = () => input.current?.click();
  const take = (picked: File | undefined) => {
    // Clear the input so picking the same file again still fires a change event.
    if (input.current) input.current.value = "";
    if (picked) onFile(picked);
  };
  const onDrop = (event: DragEvent) => {
    event.preventDefault();
    setDragging(false);
    take(event.dataTransfer.files[0]);
  };
  const failed = error !== null && error !== undefined;

  let zone;
  if (detected && file) {
    zone = (
      <>
        <FileText aria-hidden="true" className="size-8 text-primary" />
        <b className="text-[16px] leading-6 font-semibold">{file.name}</b>
        <p className="tnum text-small text-muted-foreground">
          {`${formatFileSize(file.size)} · ${formatInteger(detected.counts.lines)} data lines`}
        </p>
        <Badge variant="success">{`✓ Detected: ${formatLabels[detected.format]}`}</Badge>
        <Button variant="outline" size="sm" onClick={choose}>
          Choose another file
        </Button>
      </>
    );
  } else {
    zone = (
      <>
        <Upload aria-hidden="true" className="size-8 text-muted-foreground" />
        <b className="text-[16px] leading-6 font-semibold">
          Drop a DEGIRO or Interactive Brokers CSV export
        </b>
        <p className="text-small text-muted-foreground">or</p>
        <Button variant="outline" onClick={choose} disabled={pending}>
          {pending ? "Reading the file…" : failed ? "Choose another file" : "Choose file"}
        </Button>
        {!failed && (
          <p className="mt-1 text-small text-muted-foreground">
            .csv only. The format is detected automatically.
          </p>
        )}
      </>
    );
  }

  return (
    <div className="grid grid-cols-12 gap-4">
      <Card aria-labelledby="upload-heading" className="col-span-12 flex flex-col lg:col-span-8">
        <CardHeader>
          <CardTitle id="upload-heading">Upload a file</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-1 flex-col gap-4">
          {failed && <UploadError error={error} file={file} />}
          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={onDrop}
            aria-busy={pending || undefined}
            data-over={dragging || detected ? "true" : undefined}
            className={cn(
              "flex flex-col items-center gap-2 rounded-lg border-2 border-dashed border-input bg-card px-8 py-12 text-center",
              (dragging || detected) && "border-primary bg-target-source-subtle",
              detected && "py-10",
              failed && "border-status-error py-8",
            )}
          >
            <label className="sr-only" htmlFor="import-file">
              Choose a CSV file
            </label>
            <input
              ref={input}
              id="import-file"
              type="file"
              accept=".csv,text/csv"
              className="sr-only"
              onChange={(e) => take(e.target.files?.[0])}
            />
            {zone}
          </div>
        </CardContent>
        {footer}
      </Card>
      <SupportedExports detected={detected} />
    </div>
  );
}
