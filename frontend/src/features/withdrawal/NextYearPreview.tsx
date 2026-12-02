import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Settings } from "lucide-react";
import type { NextYearPreviewResponse } from "@/api/generated";
import { getNextYearPreviewOptions } from "@/api/generated/@tanstack/react-query.gen";
import { AdviceNotice } from "@/components/AdviceNotice";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableFooter,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatMoney } from "@/lib/format";
import { NoTargetState, SETTINGS_LINK } from "./PlanBits";
import { isoMonthLongName } from "./text";

/** No design (W15): the empty state of the plan screen, worded for next year. */
function NoTarget({ year }: { year: number }) {
  return (
    <NoTargetState
      title={`Set a yearly withdrawal target to see ${year}`}
      description="The preview spreads next year's yearly target evenly over its twelve months. Neither this year nor next year has a target yet."
    />
  );
}

/** No design (W15): skeleton card while the preview loads. */
function PreviewSkeleton() {
  return (
    <div role="status" aria-busy="true" aria-label="Loading next-year preview">
      <Skeleton className="h-96 w-full rounded-lg" />
    </div>
  );
}

/** No design (W15): the info line when the target comes from the year before. */
function PrefilledLabel({ preview }: { preview: NextYearPreviewResponse }) {
  return (
    <Alert
      tone="info"
      action={
        <Button asChild variant="outline" size="sm">
          <Link {...SETTINGS_LINK}>Set {preview.year} target</Link>
        </Button>
      }
    >
      Using {preview.target_year}&apos;s target — no target set for {preview.year} yet
    </Alert>
  );
}

/** No design (W15): twelve months, the target and the total, all as the API gives them. */
function PreviewCard({ preview }: { preview: NextYearPreviewResponse }) {
  return (
    <Card className="flex flex-col gap-4 p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-section-title">Next-year preview {preview.year}</h2>
        <Button asChild variant="outline" size="sm">
          <Link {...SETTINGS_LINK}>
            <Settings aria-hidden="true" />
            Edit target in Withdrawal settings
          </Link>
        </Button>
      </div>
      <p className="text-small text-muted-foreground">
        Yearly target{" "}
        <b data-testid="preview-target" className="tnum font-semibold text-foreground">
          {preview.target === null ? "" : formatMoney(preview.target)}
        </b>
        , spread evenly over the twelve months.
      </p>
      <Table aria-label={`Next-year preview for ${preview.year}`}>
        <TableHeader>
          <TableRow>
            <TableHead>Month</TableHead>
            <TableHead align="right">Amount</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {preview.months.map((m) => (
            <TableRow key={m.month}>
              <TableCell>{isoMonthLongName(m.month)}</TableCell>
              <TableCell align="right" className="tnum">
                {formatMoney(m.amount)}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
        <TableFooter>
          <TableRow>
            <TableCell>Total</TableCell>
            <TableCell align="right" className="tnum">
              {formatMoney(preview.total)}
            </TableCell>
          </TableRow>
        </TableFooter>
      </Table>
      <p className="text-small text-muted-foreground">
        From 1 January each month&apos;s real amount follows the valuation at the time.
      </p>
      <AdviceNotice />
    </Card>
  );
}

/** The Next-year preview tab: every figure comes from the API; nothing is worked out here. */
export function NextYearPreview() {
  const query = useQuery(getNextYearPreviewOptions());
  const preview = query.data;
  return (
    <div className="flex flex-col gap-4">
      {query.isPending && <PreviewSkeleton />}
      {query.isError && <Alert tone="error">Could not load the next-year preview.</Alert>}
      {preview?.status === "no-target" && <NoTarget year={preview.year} />}
      {preview && preview.status !== "no-target" && (
        <>
          {preview.status === "prefilled" && <PrefilledLabel preview={preview} />}
          <PreviewCard preview={preview} />
        </>
      )}
    </div>
  );
}
