import { useMutation } from "@tanstack/react-query";
import { useRef, useState, type DragEvent } from "react";
import type { ImportPreviewResponse } from "@/api/generated";
import { createImportMutation } from "@/api/generated/@tanstack/react-query.gen";
import { Button } from "@/components/ui/button";
import { problemDetail } from "@/lib/problem";
import { problemStatus } from "./labels";

function failureText(error: unknown): string {
  const status = problemStatus(error);
  if (status === 413) return "The file is too large (the limit is 5 MB). Nothing was imported.";
  if (status === 422) return "Unrecognised file format. Nothing was imported.";
  return `${problemDetail(error)} Nothing was imported.`;
}

/** Step 1: pick or drop a CSV; the file is read here and sent as text. */
export function UploadStep({
  onUploaded,
}: {
  onUploaded: (preview: ImportPreviewResponse) => void;
}) {
  const upload = useMutation({ ...createImportMutation(), onSuccess: onUploaded });
  const [dragging, setDragging] = useState(false);
  const input = useRef<HTMLInputElement>(null);

  const send = async (file: File | undefined) => {
    if (!file) return;
    const content = await file.text();
    // Clear the input so picking the same file again still fires a change event.
    if (input.current) input.current.value = "";
    upload.mutate({ body: { filename: file.name, content } });
  };
  const onDrop = (event: DragEvent) => {
    event.preventDefault();
    setDragging(false);
    void send(event.dataTransfer.files[0]);
  };

  return (
    <section aria-labelledby="upload-heading" className="space-y-4">
      <h2 id="upload-heading" className="text-lg font-semibold">
        Upload
      </h2>
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        className={`flex flex-col items-center gap-3 rounded-lg border-2 border-dashed p-10 text-center ${dragging ? "bg-muted" : "bg-card"}`}
      >
        <p className="text-sm">Drop a DEGIRO or Interactive Brokers CSV export</p>
        <label className="sr-only" htmlFor="import-file">
          Choose a CSV file
        </label>
        <input
          ref={input}
          id="import-file"
          type="file"
          accept=".csv,text/csv"
          className="sr-only"
          onChange={(e) => void send(e.target.files?.[0])}
        />
        <Button
          variant="outline"
          onClick={() => input.current?.click()}
          disabled={upload.isPending}
        >
          {upload.isPending ? "Reading the file…" : "Choose a file"}
        </Button>
      </div>
      {upload.isError && (
        <div role="alert" className="rounded-md border border-destructive p-3 text-sm">
          <p className="font-medium">{failureText(upload.error)}</p>
          <p className="mt-1 text-muted-foreground">
            Supported exports: DEGIRO Transactions, DEGIRO Account statement and Interactive Brokers
            Flex Query CSV files.
          </p>
        </div>
      )}
    </section>
  );
}
