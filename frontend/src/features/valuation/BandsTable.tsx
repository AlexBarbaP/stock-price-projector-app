import type { BandResponse } from "@/api/generated";
import { formatDate, formatPrice } from "@/lib/format";

/** The "Show as table" alternative to the chart (Q9): the projected bands as numbers. */
export function BandsTable({
  bands,
  modelNames,
}: {
  bands: BandResponse[];
  modelNames: Record<string, string>;
}) {
  return (
    <table aria-label="Projected bands" className="w-full text-sm">
      <thead>
        <tr className="border-b text-left">
          <th className="py-1">Band</th>
          <th className="py-1">From</th>
          <th className="py-1">To</th>
          <th className="py-1 text-right">Start price</th>
          <th className="py-1 text-right">Low</th>
          <th className="py-1 text-right">Fair</th>
          <th className="py-1 text-right">High</th>
        </tr>
      </thead>
      <tbody>
        {bands.map((b) => (
          <tr key={b.model ?? "target"} className="border-b last:border-0">
            <td className="py-1">
              {b.model === null ? "Target source" : (modelNames[b.model] ?? b.model)}
            </td>
            <td className="py-1">{formatDate(b.start_date)}</td>
            <td className="py-1">{formatDate(b.end_date)}</td>
            <td className="py-1 text-right tabular-nums">{formatPrice(b.start_price)}</td>
            <td className="py-1 text-right tabular-nums">{formatPrice(b.low)}</td>
            <td className="py-1 text-right tabular-nums">{formatPrice(b.fair)}</td>
            <td className="py-1 text-right tabular-nums">{formatPrice(b.high)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
