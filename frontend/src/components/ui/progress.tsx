import * as React from "react";
import { cn } from "@/lib/utils";

type ProgressProps = Omit<React.ComponentProps<"div">, "children"> & {
  /** Done so far (withdrawn), from the API. */
  value: number;
  /** Done by the end when the plan holds (withdrawn plus projected), from the API. */
  projected?: number;
  max: number;
};

/** Share of the track as a percentage, kept inside 0-100. */
const share = (part: number, max: number) =>
  max > 0 ? Math.min(100, Math.max(0, (part / max) * 100)) : 0;

/**
 * D00 ProgressBar (shadcn Progress extended, bundle.css .ep-progress): solid primary for what is
 * done, a hatched chart-zoom segment for what is projected, the empty track for the shortfall
 * (never red). Put the figures in a text line beside it; the bar only draws them.
 */
function Progress({ value, projected, max, className, ...props }: ProgressProps) {
  const done = share(value, max);
  const ahead = projected === undefined ? 0 : share(projected, max) - done;
  return (
    <div
      role="progressbar"
      aria-valuemin={0}
      aria-valuemax={max}
      aria-valuenow={value}
      data-slot="progress"
      className={cn(
        "relative h-2 w-full overflow-hidden rounded-full border border-border bg-muted",
        className,
      )}
      {...props}
    >
      <span
        data-segment="value"
        className="absolute inset-y-0 left-0 rounded-full bg-primary"
        style={{ width: `${done}%` }}
      />
      {ahead > 0 && (
        <span
          data-segment="projected"
          className="absolute inset-y-0 bg-[repeating-linear-gradient(135deg,var(--chart-zoom)_0_3px,transparent_3px_6px)]"
          style={{ left: `${done}%`, width: `${ahead}%` }}
        />
      )}
    </div>
  );
}

export { Progress };
