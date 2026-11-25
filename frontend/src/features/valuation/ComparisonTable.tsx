import type { ProjectionResponse } from "@/api/generated";
import { formatFraction, formatPrice } from "@/lib/format";
import { formatScore } from "./labels";
import { sourceName } from "./ValuationSummary";

const num = "py-2 text-right tabular-nums";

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
        </tr>
      </tbody>
    </table>
  );
}
