import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import type { Box3EstimateResponse } from "@/api/generated";
import { getBox3EstimateOptions } from "@/api/generated/@tanstack/react-query.gen";
import { Card, CardContent } from "@/components/ui/card";
import { PageHeader } from "@/components/PageHeader";
import { formatDate, formatMoney, formatPrice, formatRate, formatShares } from "@/lib/format";
import { parseIntegerInput } from "@/lib/integer";
import { problemDetailOr } from "@/lib/problem";

const SETTINGS = { to: "/settings", search: { section: "taxation" } } as const;

function EstimateBadge() {
  return (
    <span className="rounded-sm bg-status-info-subtle px-2 py-0.5 text-xs font-medium text-status-info-text">
      Estimate
    </span>
  );
}

function Row({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <div className={`flex justify-between gap-4 py-1 ${strong ? "font-semibold" : ""}`}>
      <dt>{label}</dt>
      <dd className="tabular-nums">{value}</dd>
    </div>
  );
}

const symbolLabel = (l: { ticker: string | null; name: string | null; symbol_id: string }) =>
  l.ticker ?? l.name ?? l.symbol_id;

function Calculation({ data }: { data: Box3EstimateResponse }) {
  const { rates } = data;
  if (!rates) return null;
  const partner = rates.fiscal_partner;
  const { base, household_allowance: allowance, household_tax: tax, owners_share: share } = data;
  const taxed = base !== null && allowance !== null && tax !== null && share !== null;
  return (
    <section aria-labelledby="calculation-heading" className="mt-6">
      <Card>
        <CardContent>
          <h2
            id="calculation-heading"
            className="mb-2 flex items-center gap-2 text-lg font-semibold"
          >
            Calculation <EstimateBadge />
          </h2>
          <dl className="text-sm">
            <Row label="Value on 1 January" value={formatMoney(data.value_on_1_january)} />
            {taxed && (
              <>
                <Row
                  label={partner ? "Allowance × 2 (fiscal partner)" : "Allowance"}
                  value={formatMoney(allowance)}
                />
                <Row label="Box 3 base" value={formatMoney(base)} strong />
              </>
            )}
            <Row label="Deemed return" value={formatRate(rates.deemed_return)} />
            <Row label="Rate" value={formatRate(rates.rate)} />
            {taxed && (
              <Row
                label={partner ? "Estimated household tax" : "Estimated tax"}
                value={formatMoney(tax)}
                strong
              />
            )}
            {taxed && partner && (
              <Row
                label={`Your estimated share (${formatRate(rates.owners_allocation)})`}
                value={formatMoney(share)}
                strong
              />
            )}
            {!taxed && partner && (
              <Row label="Your allocation" value={formatRate(rates.owners_allocation)} />
            )}
          </dl>
          <p className="mt-3 text-sm">
            <Link {...SETTINGS} className="text-primary underline">
              Edit rates for {data.year} in Settings
            </Link>
          </p>
        </CardContent>
      </Card>
    </section>
  );
}

function Holdings({ data }: { data: Box3EstimateResponse }) {
  const incomplete = data.lines.some((l) => l.price === null);
  return (
    <table className="w-full text-sm" aria-label={`Holdings on 1 January ${data.year}`}>
      <thead>
        <tr className="border-b text-left">
          <th className="py-1">Symbol</th>
          <th className="py-1 text-right">Shares</th>
          <th className="py-1 text-right">Last close on or before 1 Jan</th>
          <th className="py-1 text-right">Value</th>
        </tr>
      </thead>
      <tbody>
        {data.lines.map((l) => (
          <tr key={l.symbol_id} className="border-b">
            <td className="py-1">
              <div>{symbolLabel(l)}</div>
              {l.ticker && l.name && <div className="text-muted-foreground">{l.name}</div>}
            </td>
            <td className="py-1 text-right tabular-nums">{formatShares(l.shares)}</td>
            <td className="py-1 text-right tabular-nums">
              {l.price !== null && l.price_date !== null ? (
                <>
                  {formatPrice(l.price)}
                  <div className="text-muted-foreground">{formatDate(l.price_date)}</div>
                </>
              ) : (
                <span className="text-status-warning-text">No price</span>
              )}
            </td>
            <td className="py-1 text-right tabular-nums">
              {l.value !== null ? formatMoney(l.value) : "—"}
            </td>
          </tr>
        ))}
      </tbody>
      <tfoot>
        <tr className="font-semibold">
          <td className="py-1" colSpan={3}>
            Total on 1 January
          </td>
          <td className="py-1 text-right tabular-nums">
            {formatMoney(data.value_on_1_january)}
            {incomplete && <span className="text-status-warning-text"> (incomplete)</span>}
          </td>
        </tr>
      </tfoot>
    </table>
  );
}

function yearsFor(first: number | null, current: number, selected: number) {
  const start = Math.min(first ?? current, selected);
  const end = Math.max(current, selected);
  return Array.from({ length: end - start + 1 }, (_, i) => start + i);
}

/** D07: the Box 3 estimate for a year. Every figure comes from the API. */
export function Box3Page({
  year,
  onYearChange,
}: {
  year: number;
  onYearChange: (year: number) => void;
}) {
  const query = useQuery({
    ...getBox3EstimateOptions({ path: { year } }),
    placeholderData: (p) => p,
  });
  const loading = query.isPending || query.isPlaceholderData;
  // The previous year's figures stay only to keep the year list steady, never as this year's.
  const data = query.isPlaceholderData ? undefined : query.data;
  const unpriced = data?.lines.filter((l) => l.price === null) ?? [];
  const years = yearsFor(query.data?.first_year ?? null, new Date().getFullYear(), year);

  return (
    <>
      <PageHeader
        title="Box 3 estimate"
        meta="What your Box 3 tax would be, from your holdings on 1 January."
        actions={
          <div className="flex items-center gap-3">
            <EstimateBadge />
            <label className="flex items-center gap-2 text-sm">
              Year
              <select
                className="rounded-md border bg-background px-2 py-1"
                value={year}
                onChange={(e) => {
                  const next = parseIntegerInput(e.target.value);
                  if (next !== null) onYearChange(next);
                }}
              >
                {years.map((y) => (
                  <option key={y} value={y}>
                    {y}
                  </option>
                ))}
              </select>
            </label>
          </div>
        }
      />
      <p className="mb-4 text-sm">
        <Link to="/wallet" className="text-primary underline">
          Back to the Wallet
        </Link>
      </p>
      {loading && <p className="text-sm text-muted-foreground">Loading estimate…</p>}
      {query.isError && (
        <p role="alert" className="text-sm text-destructive">
          {problemDetailOr(query.error, "Could not load the estimate.")}
        </p>
      )}
      {data && (
        <>
          {data.no_tax_reason === "no_rates" && (
            <p className="mb-3 text-sm text-status-warning-text">
              No Box 3 rates for {data.year} yet —{" "}
              <Link {...SETTINGS} className="text-primary underline">
                add them in Settings
              </Link>
              . No tax is shown.
            </p>
          )}
          {unpriced.length > 0 && (
            <p role="alert" className="mb-3 text-sm text-status-warning-text">
              No price for {unpriced.map(symbolLabel).join(", ")} on or before 1 January, so the
              total on 1 January is incomplete
              {data.no_tax_reason === "price_missing" && " and no tax is shown"}.
            </p>
          )}
          <Holdings data={data} />
          <Calculation data={data} />
        </>
      )}
    </>
  );
}
