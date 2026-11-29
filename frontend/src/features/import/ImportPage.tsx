import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { CheckCircle2, Clock } from "lucide-react";
import { Fragment, useEffect, useRef, useState, type ReactNode } from "react";
import type { ImportConfirmed, ImportPreviewResponse } from "@/api/generated";
import {
  cancelImportMutation,
  createImportMutation,
  getImportOptions,
  getImportQueryKey,
} from "@/api/generated/@tanstack/react-query.gen";
import { EmptyState } from "@/components/EmptyState";
import { PageHeader } from "@/components/PageHeader";
import { Stepper, type Step } from "@/components/Stepper";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { ConfirmStep } from "./ConfirmStep";
import { DuplicatesStep } from "./DuplicatesStep";
import { MatchStep } from "./MatchStep";
import { PreviewStep } from "./PreviewStep";
import { StepFooter } from "./StepFooter";
import { UploadStep, type ChosenFile } from "./UploadStep";
import { STEPS, blockersAt, canLeave, formatLabels, isGone, matchWhy, plural } from "./labels";

/** The `.meta` line: parts joined by a middle dot. */
function Meta({ parts }: { parts: string[] }) {
  return (
    <>
      {parts.map((part, i) => (
        <Fragment key={part}>
          {i > 0 && <span aria-hidden="true">·</span>}
          <span>{part}</span>
        </Fragment>
      ))}
    </>
  );
}

/** The blocked badge of a step: the API's count of what stops it. */
function blockedCount(preview: ImportPreviewResponse, step: number): string | null {
  if (blockersAt(preview, step).length === 0) return null;
  if (step === 1) return `${preview.counts.errors} unreadable`;
  if (step === 2) {
    const { unresolved } = preview.match_counts;
    return `${unresolved > 0 ? unresolved : blockersAt(preview, 2).length} to resolve`;
  }
  return null;
}

function stepperSteps(
  step: number,
  preview: ImportPreviewResponse | undefined,
  state: { complete: boolean; expired: boolean; uploadFailed: boolean },
  goTo: (step: number) => void,
): Step[] {
  return STEPS.map((label, i): Step => {
    if (state.complete || i < step) {
      const back = !state.complete && !state.expired;
      return { label, state: "done", onSelect: back ? () => goTo(i) : undefined };
    }
    if (i > step) return { label, state: "upcoming" };
    if (state.expired) return { label, state: "blocked", count: "Session expired" };
    if (i === 0 && state.uploadFailed) return { label, state: "blocked", count: "Not recognised" };
    const count = preview ? blockedCount(preview, i) : null;
    return count ? { label, state: "blocked", count } : { label, state: "current" };
  });
}

/** What the reason beside Continue says on a step, and whether it blocks. */
function stepWhy(step: number, preview: ImportPreviewResponse): string | undefined {
  if (canLeave(preview, step)) {
    return step === 0
      ? "Next, every row is read and shown to you. Nothing is saved yet."
      : undefined;
  }
  if (step === 1)
    return `Continue is disabled: ${plural(preview.counts.errors, "row is", "rows are")} unreadable.`;
  if (step === 2) return matchWhy(preview.match_counts);
  return "Continue is disabled: there is nothing new to add.";
}

/** The Preview card while the preview is read (Preview-loading). */
function PreviewLoading() {
  return (
    <Card aria-labelledby="preview-loading-heading" aria-busy="true">
      <CardHeader
        actions={
          <>
            <Skeleton className="h-7 w-[72px] rounded-full" />
            <Skeleton className="h-7 w-[104px] rounded-full" />
            <Skeleton className="h-7 w-[104px] rounded-full" />
          </>
        }
      >
        <CardTitle id="preview-loading-heading">Preview</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <Skeleton className="h-[18px] w-[120px]" />
        {Array.from({ length: 8 }, (_, i) => (
          <Skeleton key={i} className="h-4 w-full" />
        ))}
      </CardContent>
      <StepFooter
        why="Reading your file. Continue is available when every row has been checked."
        action={<Button disabled>Continue to match</Button>}
      />
    </Card>
  );
}

/** D06: upload, preview, match, skip duplicates, confirm. */
export function ImportPage() {
  const queryClient = useQueryClient();
  const [importId, setImportId] = useState<string | null>(null);
  const [step, setStep] = useState(0);
  const [file, setFile] = useState<ChosenFile | null>(null);
  const [result, setResult] = useState<ImportConfirmed | null>(null);
  const [expired, setExpired] = useState(false);
  const path = { import_id: importId ?? "" };
  const query = useQuery({
    ...getImportOptions({ path }),
    enabled: importId !== null,
    staleTime: Infinity,
    retry: false,
  });
  const cancel = useMutation(cancelImportMutation());
  const store = (preview: ImportPreviewResponse) =>
    queryClient.setQueryData(getImportQueryKey({ path: { import_id: preview.id } }), preview);
  const upload = useMutation({
    ...createImportMutation(),
    onSuccess: (preview) => {
      store(preview);
      setImportId(preview.id);
      setStep(0);
    },
  });
  const bodyRef = useRef<HTMLDivElement>(null);

  const reset = () => {
    setImportId(null);
    setStep(0);
    setFile(null);
    setResult(null);
    setExpired(false);
    upload.reset();
  };
  /** Drops the live import, if any, and starts over at Upload. */
  const startOver = () => {
    if (importId !== null && result === null && !expired) cancel.mutate({ path });
    reset();
  };
  const send = async (picked: File) => {
    if (importId !== null) cancel.mutate({ path });
    setImportId(null);
    setFile({ name: picked.name, size: picked.size });
    const content = await picked.text();
    upload.mutate({ body: { filename: picked.name, content } });
  };

  const preview = importId === null ? undefined : query.data;
  const gone = expired || (query.isError && isGone(query.error));
  const complete = result !== null;
  const goTo = (next: number) => setStep(next);
  const steps = stepperSteps(
    step,
    preview,
    { complete, expired: gone, uploadFailed: upload.isError },
    goTo,
  );

  const continueTo = (next: number, label: string, enabled: boolean) => (
    <Button onClick={() => setStep(next)} disabled={!enabled}>
      {label}
    </Button>
  );
  const footerFor = (current: number, data: ImportPreviewResponse): ReactNode => {
    const why = stepWhy(current, data);
    const ok = canLeave(data, current);
    const next = STEPS[current + 1] ?? "";
    return (
      <StepFooter
        onBack={current > 0 ? () => setStep(current - 1) : undefined}
        why={why}
        blocking={!ok && current !== 3}
        icon={!(ok && current === 0)}
        action={continueTo(current + 1, `Continue to ${next.toLowerCase()}`, ok)}
      />
    );
  };

  let body: ReactNode;
  let meta: string[];
  if (complete) {
    meta = ["Finished", file?.name ?? ""];
    body = (
      <Card aria-label="Import complete" role="status">
        <EmptyState
          icon={CheckCircle2}
          tone="success"
          title="Import complete"
          description={`${plural(result.written, "transaction was", "transactions were")} added to your Wallet. ${plural(result.skipped, "duplicate was", "duplicates were")} skipped.`}
          actions={
            <>
              <Button asChild>
                <Link to="/wallet">Go to Wallet</Link>
              </Button>
              <Button variant="outline" onClick={reset}>
                Import another file
              </Button>
            </>
          }
        />
      </Card>
    );
  } else if (importId !== null && gone) {
    meta = ["Session ended"];
    body = (
      <Card aria-label="Import session expired">
        <EmptyState
          icon={Clock}
          title="Import session expired"
          description="This import was left open too long, so the uploaded file was discarded. Nothing was imported and your Wallet is unchanged."
          actions={
            <>
              <Button onClick={reset}>Start a new import</Button>
              <Button variant="outline" asChild>
                <Link to="/wallet">Go to Wallet</Link>
              </Button>
            </>
          }
        />
      </Card>
    );
  } else if (step === 0) {
    meta = ["Step 1 of 5", "Nothing is saved until you confirm in step 5"];
    const failed = upload.isError;
    let footer: ReactNode;
    if (preview) footer = footerFor(0, preview);
    else
      footer = (
        <StepFooter
          why={failed ? "Upload a supported file to continue." : "Choose a file to continue."}
          action={<Button disabled>Continue</Button>}
        />
      );
    body = (
      <UploadStep
        detected={preview}
        file={file}
        pending={upload.isPending}
        error={upload.isError ? upload.error : null}
        onFile={(picked) => void send(picked)}
        footer={footer}
      />
    );
  } else if (!preview) {
    meta = [`Step ${step + 1} of 5`, file?.name ?? ""];
    body = <PreviewLoading />;
  } else {
    meta = [`Step ${step + 1} of 5`, file?.name ?? "", formatLabels[preview.format]];
    if (step === 1) {
      body = (
        <PreviewStep preview={preview} onUploadFixed={startOver} footer={footerFor(1, preview)} />
      );
    } else if (step === 2) {
      body = (
        <MatchStep
          preview={preview}
          onPreview={store}
          onGone={() => setExpired(true)}
          onRefresh={() => void query.refetch()}
          refreshing={query.isFetching}
          onUploadAnother={startOver}
          footer={footerFor(2, preview)}
        />
      );
    } else if (step === 3) {
      body = (
        <DuplicatesStep
          preview={preview}
          onUploadAnother={startOver}
          footer={footerFor(3, preview)}
        />
      );
    } else {
      body = (
        <ConfirmStep
          preview={preview}
          onBack={() => setStep(3)}
          onDone={setResult}
          onGone={() => setExpired(true)}
        />
      );
    }
  }

  const ready = preview !== undefined;
  // Each new step: focus its heading, which announces it and keeps focus when Continue or
  // Confirm unmount.
  useEffect(() => {
    if (!ready && !complete && !gone) return;
    const heading = bodyRef.current?.querySelector("h2");
    if (!heading) return;
    heading.setAttribute("tabindex", "-1");
    heading.focus();
  }, [ready, step, complete, gone, importId]);

  const live = preview !== undefined && !gone && !complete;
  return (
    <>
      <PageHeader
        title="Import transactions"
        meta={<Meta parts={meta.filter((part) => part !== "")} />}
        actions={
          live ? (
            <Button variant="ghost" onClick={startOver}>
              Cancel import
            </Button>
          ) : undefined
        }
      />
      <Card aria-label="Import progress" className="mb-6">
        <CardContent className="py-4">
          <Stepper aria-label="Import steps" steps={steps} />
        </CardContent>
      </Card>
      <div ref={bodyRef}>{body}</div>
    </>
  );
}
