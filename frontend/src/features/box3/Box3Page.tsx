import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Info } from "lucide-react";
import { useId } from "react";
import type { Box3EstimateResponse } from "@/api/generated";
import {
  getBox3EstimateOptions,
  listBox3RatesOptions,
} from "@/api/generated/@tanstack/react-query.gen";
import { PageHeader } from "@/components/PageHeader";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDate } from "@/lib/format";
import { parseIntegerInput } from "@/lib/integer";
import { problemDetailOr } from "@/lib/problem";
import { Box3Calculation } from "./Box3Calculation";
import { Box3Holdings } from "./Box3Holdings";
import { Box3Rates } from "./Box3Rates";
import { Box3Skeleton } from "./Box3Skeleton";
import { SETTINGS, symbolLabel } from "./box3";

function yearsFor(first: number | null, last: number | null, selected: number) {
  if (last === null) return [selected];
  const start = Math.min(first ?? last - 1, selected);
  const end = Math.max(last, selected);
  return Array.from({ length: end - start + 1 }, (_, i) => start + i);
}

const MetaLine = ({ first, second }: { first: string; second: string }) => (
  <>
    <span>{first}</span>
    <span aria-hidden="true">·</span>
    <span>{second}</span>
  </>
);

function Meta({ data, year }: { data: Box3EstimateResponse | undefined; year: number }) {
  if (data === undefined) return <Skeleton className="h-3.5 w-[300px]" />;
  const day = formatDate(data.value_date);
  if (data.rates === null) return <MetaLine first={`Tax year ${year}`} second="No rates set" />;
  if (!data.value_date_reached) {
    return <MetaLine first={`Tax year ${year}`} second={`${day} is still ahead`} />;
  }
  return (
    <MetaLine first={`Holdings on ${day}`} second="Prices: last close on or before that date" />
  );
}

function Notices({ data }: { data: Box3EstimateResponse }) {
  const { year } = data;
  const day = formatDate(data.value_date);
  const unpriced = data.lines.filter((l) => l.price === null);
  return (
    <>
      {data.rates === null && (
        <Alert
          tone="warning"
          title={`No Box 3 rates for ${year} yet — add them in Settings`}
          action={
            <Button variant="outline" size="sm" asChild>
              <Link {...SETTINGS}>Add rates for {year}</Link>
            </Button>
          }
        >
          The app never reuses another year's rates, so there is no estimate until you add the
          deemed return, tax-free allowance and rate for {year}.
        </Alert>
      )}
      {unpriced.length > 0 && (
        // Not in the design (BX-08): the missing-price warning, in the warning tone.
        <Alert tone="warning">
          No price for {unpriced.map(symbolLabel).join(", ")} on or before {day}, so the total on{" "}
          {day} is incomplete
          {data.no_tax_reason === "price_missing" && " and no tax is shown"}.
        </Alert>
      )}
    </>
  );
}

const TRAIL = [<Link to="/wallet">Wallet</Link>, "Box 3 estimate"];

const ESTIMATE_BADGE = (
  <Badge variant="info">
    <Info aria-hidden="true" />
    Estimate
  </Badge>
);

const ESTIMATE_NOTE = (
  <Alert tone="info" role="note" title="This is an estimate, not a tax assessment">
    It uses the rates you entered in Settings and covers this portfolio only. Savings, debts and a
    fiscal partner are not included, so the amount you actually owe can differ.
  </Alert>
);

/**
 * D07: the Box 3 estimate. The year is the one in the URL when the API accepts it (up to its
 * `last_year`), else the API's `current_year`; the page never reads the browser clock.
 */
export function Box3Page({
  year: requested,
  onYearChange,
}: {
  year?: number;
  onYearChange: (year: number) => void;
}) {
  const years = useQuery(listBox3RatesOptions());
  if (years.data === undefined) {
    // The valid years are not known yet: the header's shape with a skeleton where the picker goes.
    return (
      <>
        <PageHeader
          title="Box 3 estimate"
          breadcrumb={TRAIL}
          titleAdornment={ESTIMATE_BADGE}
          actions={<Skeleton className="h-9 w-[120px]" />}
        />
        {years.isError ? (
          <Alert tone="error">{problemDetailOr(years.error, "Could not load the estimate.")}</Alert>
        ) : (
          <div className="flex flex-col gap-4">
            {ESTIMATE_NOTE}
            <Box3Skeleton />
          </div>
        )}
      </>
    );
  }
  const { current_year: current, last_year: last } = years.data;
  const year = requested !== undefined && requested <= last ? requested : current;
  return <Box3Estimate year={year} onYearChange={onYearChange} />;
}

function Box3Estimate({
  year,
  onYearChange,
}: {
  year: number;
  onYearChange: (year: number) => void;
}) {
  const labelId = useId();
  const query = useQuery({
    ...getBox3EstimateOptions({ path: { year } }),
    placeholderData: (p) => p,
  });
  const loading = query.isPending || query.isPlaceholderData;
  // The previous year's figures stay only to keep the year list steady, never as this year's.
  const data = query.isPlaceholderData ? undefined : query.data;
  const years = yearsFor(query.data?.first_year ?? null, query.data?.last_year ?? null, year);

  return (
    <>
      <PageHeader
        title="Box 3 estimate"
        breadcrumb={TRAIL}
        titleAdornment={ESTIMATE_BADGE}
        meta={query.isError ? undefined : <Meta data={data} year={year} />}
        actions={
          <>
            <span id={labelId} className="text-small text-muted-foreground">
              Tax year
            </span>
            <Select
              value={String(year)}
              onValueChange={(next) => {
                const parsed = parseIntegerInput(next);
                if (parsed !== null) onYearChange(parsed);
              }}
            >
              <SelectTrigger aria-labelledby={labelId} className="tnum w-[120px]">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {years.map((y) => (
                  <SelectItem key={y} value={String(y)} className="tnum">
                    {y}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </>
        }
      />
      <div className="flex flex-col gap-4">
        {query.isError && (
          <Alert tone="error">{problemDetailOr(query.error, "Could not load the estimate.")}</Alert>
        )}
        {(loading || data?.rates) && ESTIMATE_NOTE}
        {loading && !query.isError && <Box3Skeleton />}
        {data && (
          <>
            <Notices data={data} />
            <div className="grid grid-cols-12 items-start gap-4">
              <div className="col-span-7 flex flex-col gap-4">
                <Box3Holdings data={data} />
                <Box3Rates data={data} />
              </div>
              <div className="col-span-5">
                <Box3Calculation data={data} />
              </div>
            </div>
          </>
        )}
      </div>
    </>
  );
}
