import * as React from "react";
import { cn } from "@/lib/utils";

type InputProps = Omit<React.ComponentProps<"input">, "prefix"> & {
  /** A unit before the value ("€"); shown beside it, never inside it (FormField README). */
  prefix?: React.ReactNode;
  /** A unit or hint after the value ("shares", "%"). */
  suffix?: React.ReactNode;
  /** A number: right-aligned with tabular numerals. */
  numeric?: boolean;
};

/** The control look (.ep-input): input border, card fill, shadow-xs, 2px ring outline on focus. */
const field =
  "h-control-height w-full min-w-0 rounded-md border border-input bg-card px-3 text-sm text-foreground shadow-xs placeholder:text-muted-foreground aria-invalid:border-destructive disabled:bg-muted disabled:text-muted-foreground disabled:cursor-not-allowed";

/**
 * D00 Input (bundle.css .ep-input, .ep-adorn), with an optional prefix and suffix. They are read as
 * the description, so leave the unit out of the label ("Price", not "Price (€)").
 */
function Input({ className, type, prefix, suffix, numeric = false, ...props }: InputProps) {
  const adornId = React.useId();
  const prefixId = `${adornId}-prefix`;
  const suffixId = `${adornId}-suffix`;
  const describedBy =
    [
      props["aria-describedby"],
      prefix !== undefined ? prefixId : undefined,
      suffix !== undefined ? suffixId : undefined,
    ]
      .filter(Boolean)
      .join(" ") || undefined;
  const numbers = numeric && "tnum text-right";
  if (prefix === undefined && suffix === undefined) {
    return (
      <input
        type={type}
        data-slot="input"
        className={cn(field, "focus-visible:outline-offset-1", numbers, className)}
        {...props}
      />
    );
  }
  // The adorned field is the box; the input inside it has no border of its own.
  return (
    <div
      data-slot="input-group"
      className={cn(
        field,
        "flex items-center gap-2 focus-within:outline-2 focus-within:outline-offset-1 focus-within:outline-ring has-[input:disabled]:bg-muted has-[input:disabled]:text-muted-foreground has-[input[aria-invalid=true]]:border-destructive",
        className,
      )}
    >
      {prefix !== undefined && (
        <span id={prefixId} className="shrink-0 text-muted-foreground">
          {prefix}
        </span>
      )}
      <input
        type={type}
        data-slot="input"
        className={cn(
          "h-full w-full min-w-0 bg-transparent outline-none placeholder:text-muted-foreground focus-visible:outline-none disabled:cursor-not-allowed",
          numbers,
        )}
        {...props}
        aria-describedby={describedBy}
      />
      {suffix !== undefined && (
        <span id={suffixId} className="shrink-0 text-muted-foreground">
          {suffix}
        </span>
      )}
    </div>
  );
}

export { Input };
