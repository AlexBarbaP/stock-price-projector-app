import { CalendarDays } from "lucide-react";
import { useEffect, useId, useRef, useState } from "react";
import { FormField } from "@/components/FormField";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";

export type DateRange = { from?: string; to?: string };

/** The control's text: "All dates", "1 sep 2026 – 21 nov 2026", or one end of an open range. */
function rangeText({ from, to }: DateRange): string {
  if (from && to) return `${formatDate(from)} – ${formatDate(to)}`;
  if (from) return `From ${formatDate(from)}`;
  if (to) return `Until ${formatDate(to)}`;
  return "All dates";
}

/**
 * D05 date-range filter (bundle.css .ep-select with a calendar icon): one control that shows the
 * range and opens a From and To pair on the popover surface. Each change is reported at once; Esc
 * or a click outside closes it.
 */
export function DateRangeFilter({
  from,
  to,
  onChange,
  className,
}: DateRange & { onChange: (range: DateRange) => void; className?: string }) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const textId = useId();

  useEffect(() => {
    if (!open) return;
    const outside = (event: PointerEvent) => {
      if (!root.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown", outside);
    return () => document.removeEventListener("pointerdown", outside);
  }, [open]);

  const close = () => {
    setOpen(false);
    button.current?.focus();
  };
  const set = (patch: DateRange) => onChange({ from, to, ...patch });

  return (
    <div ref={root} className={cn("relative", className)}>
      <button
        ref={button}
        type="button"
        aria-label="Filter by date range"
        aria-describedby={textId}
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className={cn(
          "tnum flex h-control-height w-full items-center gap-2 rounded-md border border-input bg-card px-3 text-left text-sm whitespace-nowrap shadow-xs focus-visible:outline-offset-1",
          !from && !to ? "text-muted-foreground" : "text-foreground",
        )}
      >
        <CalendarDays aria-hidden="true" className="size-4 shrink-0 text-muted-foreground" />
        <span id={textId} className="truncate">
          {rangeText({ from, to })}
        </span>
      </button>
      {open && (
        <div
          role="group"
          aria-label="Date range"
          className="absolute top-full left-0 z-50 mt-1 grid w-72 grid-cols-2 gap-3 rounded-md border border-border bg-popover p-3 text-popover-foreground shadow-md"
          onKeyDown={(event) => {
            if (event.key === "Escape") {
              event.stopPropagation();
              close();
            }
          }}
        >
          <FormField
            label="From"
            type="date"
            value={from ?? ""}
            max={to}
            onChange={(e) => set({ from: e.target.value || undefined })}
          />
          <FormField
            label="To"
            type="date"
            value={to ?? ""}
            min={from}
            onChange={(e) => set({ to: e.target.value || undefined })}
          />
        </div>
      )}
    </div>
  );
}
