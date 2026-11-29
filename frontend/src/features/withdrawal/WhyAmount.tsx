import { Link } from "@tanstack/react-router";
import type { PlanMonthResponse, PlanResponse, ScalingBodyOutput } from "@/api/generated";
import { Card } from "@/components/ui/card";
import { LABEL_TEXT, ValuationLabelBadge } from "@/components/ValuationLabelBadge";
import { formatMoney, formatMultiplier, formatScore, formatShortDate } from "@/lib/format";
import { cn } from "@/lib/utils";
import { SETTINGS_LINK } from "./PlanBits";
import { isZeroAmount, monthLongName, monthName, openMonthsText, recordedDaysText } from "./text";

function Row({
  term,
  value,
  strong,
  rule,
}: {
  term: string;
  value: string;
  strong?: boolean;
  rule?: boolean;
}) {
  const line = cn(rule && "border-t border-border pt-1.5", strong ? "font-semibold" : undefined);
  return (
    <>
      <dt className={cn(line, !strong && "text-muted-foreground")}>{term}</dt>
      <dd className={cn("tnum text-right", line)}>{value}</dd>
    </>
  );
}

/** The months left in the design's words: "nov, dec", "mar – dec". */
function monthsLeftText(plan: PlanResponse) {
  const open = (plan.months ?? []).filter((m) => m.kind !== "past").map((m) => m.month);
  if (open.length > 2) return openMonthsText(open);
  return open.map((m) => monthName(m).toLowerCase()).join(", ");
}

function MultipliersHelp({ scaling }: { scaling: ScalingBodyOutput | undefined }) {
  return (
    <p className="mt-auto text-small text-muted-foreground">
      Portfolio score is the holdings-weighted score of your ETFs.
      {scaling &&
        ` Multipliers: Overpriced × ${formatMultiplier(scaling.overpriced)} · On price × ${formatMultiplier(scaling.on_price)} · Underpriced × ${formatMultiplier(scaling.underpriced)}.`}{" "}
      <Link {...SETTINGS_LINK} className="text-primary underline underline-offset-2">
        Change
      </Link>
    </p>
  );
}

/** "− recorded on 3 nov", or "− withdrawn" when only dividends count this month. */
function recordedTerm(month: PlanMonthResponse) {
  const days = recordedDaysText(month.recorded ?? []);
  return days ? `− recorded ${days}` : "− withdrawn";
}

/**
 * D09 "Why {month}'s amount" (WP-11): still to withdraw at the start of the month, the months
 * left, the base amount and the scaling for the month's label, then what was recorded and what is
 * still to sell. All values are the API's; nothing is worked out here.
 */
export function WhyAmount({
  plan,
  month,
  scaling,
}: {
  plan: PlanResponse;
  month: PlanMonthResponse;
  scaling: ScalingBodyOutput | undefined;
}) {
  const name = monthLongName(month.month);
  const nothing = month.nothing_to_sell !== null;
  const label = month.portfolio_label ?? null;
  const start = formatShortDate(`${plan.year}-${String(month.month).padStart(2, "0")}-01`);
  const stillToSell = month.still_to_sell ?? "0";
  return (
    <Card aria-labelledby="why-heading" className="col-span-12 gap-2.5 p-5 lg:col-span-4">
      <div className="flex items-baseline justify-between gap-2">
        <h2 id="why-heading" className="text-card-title">
          {nothing ? `Why nothing in ${name}` : `Why ${name}'s amount`}
        </h2>
        {label && <ValuationLabelBadge label={label} score={plan.portfolio_score} />}
      </div>
      <dl className="grid grid-cols-[1fr_auto] gap-x-3 gap-y-1.5 text-small">
        {month.still_to_withdraw_at_start != null && (
          <Row
            term={`Still to withdraw on ${start}`}
            value={formatMoney(month.still_to_withdraw_at_start)}
          />
        )}
        {month.months_left != null && (
          <Row term={`÷ months left (${monthsLeftText(plan)})`} value={`÷ ${month.months_left}`} />
        )}
        {month.base_amount != null && (
          <Row term="Base amount" value={formatMoney(month.base_amount)} />
        )}
        {label && month.multiplier != null && (
          <Row
            term={`× scaling for ${LABEL_TEXT[label]}`}
            value={`× ${formatMultiplier(month.multiplier)}`}
          />
        )}
        {!nothing && month.amount !== null && (
          <Row term={`${name} amount`} value={formatMoney(month.amount)} strong rule />
        )}
        {!nothing && !isZeroAmount(month.withdrawn) && (
          <Row term={recordedTerm(month)} value={`−${formatMoney(month.withdrawn)}`} />
        )}
        <Row
          term="Still to sell this month"
          value={nothing ? formatMoney(stillToSell) : `≈ ${formatMoney(stillToSell)}`}
          strong
          rule={nothing}
        />
      </dl>
      {month.nothing_to_sell === "portfolio-underpriced" && plan.portfolio_score != null ? (
        <p className="mt-auto text-small text-muted-foreground">
          The holdings-weighted portfolio score is {formatScore(plan.portfolio_score)}. Underpriced
          ETFs are never sold.
        </p>
      ) : (
        <MultipliersHelp scaling={scaling} />
      )}
    </Card>
  );
}
