import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import type { ImportPreviewResponse } from "@/api/generated";
import {
  cancelImportMutation,
  getImportOptions,
  getImportQueryKey,
} from "@/api/generated/@tanstack/react-query.gen";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/features/shell/PageHeader";
import { ConfirmStep } from "./ConfirmStep";
import { DuplicatesStep } from "./DuplicatesStep";
import { MatchStep } from "./MatchStep";
import { PreviewStep } from "./PreviewStep";
import { UploadStep } from "./UploadStep";
import { formatLabels, isGone, STEPS } from "./labels";

function Stepper({ current }: { current: number }) {
  return (
    <ol aria-label="Import steps" className="mb-6 flex gap-4 text-sm">
      {STEPS.map((name, i) => (
        <li
          key={name}
          aria-current={i === current ? "step" : undefined}
          className={i === current ? "font-semibold" : "text-muted-foreground"}
        >
          {`${i + 1}. ${name}`}
        </li>
      ))}
    </ol>
  );
}

/** Whether Continue may leave this step; the API's own verdicts decide, nothing is recomputed. */
function canContinue(step: number, preview: ImportPreviewResponse): boolean {
  if (step === 1) return preview.counts.errors === 0;
  if (step === 2) return preview.can_confirm;
  return true;
}

/** D06: upload, preview, match, skip duplicates, confirm. */
export function ImportPage() {
  const queryClient = useQueryClient();
  const [importId, setImportId] = useState<string | null>(null);
  const [step, setStep] = useState(0);
  const [done, setDone] = useState(false);
  const [expired, setExpired] = useState(false);
  const path = { import_id: importId ?? "" };
  const query = useQuery({
    ...getImportOptions({ path }),
    enabled: importId !== null,
    staleTime: Infinity,
    retry: false,
  });
  const cancel = useMutation(cancelImportMutation());
  const bodyRef = useRef<HTMLDivElement>(null);

  const reset = () => {
    setImportId(null);
    setStep(0);
    setDone(false);
    setExpired(false);
  };
  const store = (preview: ImportPreviewResponse) =>
    queryClient.setQueryData(getImportQueryKey({ path: { import_id: preview.id } }), preview);
  const cancelImport = () => {
    if (importId !== null) cancel.mutate({ path }, { onSettled: reset });
  };

  const preview = query.data;
  const gone = expired || (query.isError && isGone(query.error));

  let body;
  if (importId === null) {
    body = (
      <UploadStep
        onUploaded={(p) => {
          store(p);
          setImportId(p.id);
          setStep(0);
        }}
      />
    );
  } else if (gone) {
    body = (
      <div role="alert" className="space-y-3 text-sm">
        <p className="font-medium">
          This import expired or no longer exists. Nothing was imported.
        </p>
        <Button onClick={reset}>Start again</Button>
      </div>
    );
  } else if (!preview) {
    body = <p className="text-sm text-muted-foreground">Loading the preview…</p>;
  } else if (step === 0) {
    body = (
      <div className="space-y-3">
        <h2 className="text-lg font-semibold">Upload</h2>
        <p className="text-sm font-medium">{`Detected: ${formatLabels[preview.format]}`}</p>
      </div>
    );
  } else if (step === 1) {
    body = <PreviewStep preview={preview} />;
  } else if (step === 2) {
    body = (
      <MatchStep
        preview={preview}
        onPreview={store}
        onGone={() => setExpired(true)}
        onRefresh={() => void query.refetch()}
        refreshing={query.isFetching}
      />
    );
  } else if (step === 3) {
    body = <DuplicatesStep preview={preview} />;
  } else {
    body = (
      <ConfirmStep preview={preview} onDone={() => setDone(true)} onGone={() => setExpired(true)} />
    );
  }

  const ready = preview !== undefined;
  // Each new step: focus its heading, which announces it and keeps focus when Continue or
  // Confirm unmount.
  useEffect(() => {
    if (!ready) return;
    const heading = bodyRef.current?.querySelector("h2");
    if (!heading) return;
    heading.setAttribute("tabindex", "-1");
    heading.focus();
  }, [ready, step, done, importId]);

  const showNav = preview !== undefined && !gone && !done;
  return (
    <>
      <PageHeader
        title="Import"
        description="Bring in a broker CSV export. Nothing is saved until you confirm."
      />
      {!done && <Stepper current={step} />}
      <div ref={bodyRef}>{body}</div>
      {showNav && (
        <div className="mt-6 flex gap-2">
          <Button variant="outline" onClick={cancelImport}>
            Cancel import
          </Button>
          {step > 0 && (
            <Button variant="outline" onClick={() => setStep(step - 1)}>
              Back
            </Button>
          )}
          {step < STEPS.length - 1 && (
            <Button onClick={() => setStep(step + 1)} disabled={!canContinue(step, preview)}>
              Continue
            </Button>
          )}
        </div>
      )}
    </>
  );
}
