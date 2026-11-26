import type { AccuracyResponse, ProjectionResponse } from "@/api/generated";
import { formatFraction, formatPrice, formatRatio, formatSignedRatio } from "@/lib/format";
import { InfoTip } from "./InfoTip";
import { formatScore, sourceName } from "./labels";

const num = "py-2 text-right tabular-nums";

const ACCURACY_HELP =
  "Hit rate: share of past dates where the high was reached within the same window length. " +
  "Median error: typical distance between the fair target and the actual price at window end " +
  "(below zero: the fair target was too high).";

/** The three accuracy cells; every figure and state comes from the API. */
function AccuracyCells({
  accuracy: a,
  shownReason,
}: {
  accuracy: AccuracyResponse;
  /** A reason the row's targets cells already give, so it is not repeated here. */
  shownReason?: string | null;
}) {
  if (a.status === "not_enough_history") {
    return (
      <td colSpan={3} className="py-2 text-right text-muted-foreground">
        Not enough history ({a.samples ?? 0})
      </td>
    );
  }
  if (a.status === "not_applicable" || a.hit_rate === null || a.median_error === null) {
    return (
      <td colSpan={3} className="py-2 text-right text-muted-foreground">
        n/a{a.reason && a.reason !== shownReason ? <div className="text-xs">{a.reason}</div> : null}
      </td>
    );
  }
  return (
    <>
      <td className={num}>{formatRatio(a.hit_rate)}</td>
      <td className={num}>
        {a.median_abs_error === null ? (
          formatSignedRatio(a.median_error)
        ) : (
          <InfoTip text={`Median absolute error: ${formatRatio(a.median_abs_error)}`}>
            {formatSignedRatio(a.median_error)}
          </InfoTip>
        )}
      </td>
      <td className={num}>{a.samples}</td>
    </>
  );
}

/** D08 comparison table: one row per model and a final emphasised row for the target source. */
export function ComparisonTable({ projection: p }: { projection: ProjectionResponse }) {
  const source = p.target_source;
  return (
    <table aria-label="Model comparison" className="w-full text-sm">
      <thead>
        <tr className="border-b text-left">
          <th className="py-2">Model</th>
          <th className="py-2 text-right">Low</th>
          <th className="py-2 text-right">Fair</th>
          <th className="py-2 text-right">High</th>
          <th className="py-2 text-right">Score</th>
          <th className="py-2 text-right">
            Hit rate{" "}
            <InfoTip
              label="About hit rate and median error"
              text={ACCURACY_HELP}
              className="text-muted-foreground"
            >
              ⓘ
            </InfoTip>
          </th>
          <th className="py-2 text-right">Median error</th>
          <th className="py-2 text-right">Samples</th>
        </tr>
      </thead>
      <tbody>
        {p.models.map((m) => (
          <tr key={m.model} className="border-b">
            <td className="py-2">
              <div>{m.model_name}</div>
              {m.model === "monte_carlo" && m.touch_probability !== null && (
                <div className="text-xs text-muted-foreground">
                  Chance to touch high: {formatFraction(m.touch_probability)}
                </div>
              )}
              {m.targets && m.score === null && (
                <div className="text-xs text-muted-foreground">adds targets only</div>
              )}
            </td>
            {m.targets ? (
              <>
                <td className={num}>{formatPrice(m.targets.low)}</td>
                <td className={num}>{formatPrice(m.targets.fair)}</td>
                <td className={num}>{formatPrice(m.targets.high)}</td>
              </>
            ) : (
              <td colSpan={3} className="py-2 text-right text-muted-foreground">
                No value{m.no_value_reason ? ` — ${m.no_value_reason}` : ""}
              </td>
            )}
            <td className={num}>{m.score === null ? "—" : formatScore(m.score)}</td>
            <AccuracyCells accuracy={m.accuracy} shownReason={m.no_value_reason} />
          </tr>
        ))}
        <tr className="bg-muted font-semibold">
          <td className="py-2 pl-2">{sourceName(p)}</td>
          {source.targets ? (
            <>
              <td className={num}>{formatPrice(source.targets.low)}</td>
              <td className={num}>{formatPrice(source.targets.fair)}</td>
              <td className={num}>{formatPrice(source.targets.high)}</td>
            </>
          ) : (
            <td colSpan={3} className="py-2 text-right">
              No value
            </td>
          )}
          <td className={`${num} pr-2`}>
            {source.score === null ? "—" : formatScore(source.score)}
          </td>
          <AccuracyCells accuracy={source.accuracy} />
        </tr>
      </tbody>
    </table>
  );
}
