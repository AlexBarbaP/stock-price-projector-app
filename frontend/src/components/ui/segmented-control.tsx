import * as ToggleGroupPrimitive from "@radix-ui/react-toggle-group";
import * as React from "react";
import { cn } from "@/lib/utils";

export type SegmentOption<T extends string> = { value: T; label: React.ReactNode };

type SegmentedControlProps<T extends string> = {
  options: readonly SegmentOption<T>[];
  value: T;
  onValueChange: (value: T) => void;
  /** Called on every press of an option, also of the selected one (which `onValueChange` skips). */
  onPress?: (value: T) => void;
  /** The option the API suggests: it keeps a small info dot, also when another one is picked. */
  suggested?: T;
  "aria-label"?: string;
  "aria-labelledby"?: string;
  className?: string;
  disabled?: boolean;
};

/**
 * D00 SegmentedControl (shadcn ToggleGroup type="single", bundle.css .ep-seg): switches a view
 * between 2-7 named options. Exactly one is always selected; arrow keys move between segments.
 */
function SegmentedControl<T extends string>({
  options,
  value,
  onValueChange,
  onPress,
  suggested,
  className,
  disabled,
  ...aria
}: SegmentedControlProps<T>) {
  const hintId = React.useId();
  return (
    <ToggleGroupPrimitive.Root
      type="single"
      data-slot="segmented-control"
      value={value}
      // Radix sends "" when the selected segment is pressed again; the control never deselects.
      onValueChange={(next) => {
        if (next) onValueChange(next as T);
      }}
      disabled={disabled}
      className={cn(
        "inline-flex w-fit gap-0.5 rounded-md border border-border bg-muted p-[3px]",
        className,
      )}
      {...aria}
    >
      {options.map((option) => {
        const isSuggested = option.value === suggested;
        return (
          <ToggleGroupPrimitive.Item
            key={option.value}
            value={option.value}
            onClick={() => onPress?.(option.value)}
            data-suggested={isSuggested ? "true" : undefined}
            aria-describedby={isSuggested ? hintId : undefined}
            className={cn(
              "tnum relative h-7 min-w-10 rounded-sm px-3 text-small font-medium text-muted-foreground hover:text-foreground disabled:cursor-not-allowed disabled:opacity-50",
              "data-[state=on]:bg-card data-[state=on]:text-foreground data-[state=on]:shadow-xs data-[state=on]:outline data-[state=on]:outline-border",
            )}
          >
            {option.label}
            {isSuggested && (
              <span
                aria-hidden="true"
                className="absolute top-[3px] right-1 size-[5px] rounded-full bg-status-info"
              />
            )}
          </ToggleGroupPrimitive.Item>
        );
      })}
      {suggested !== undefined && (
        <span id={hintId} hidden>
          Suggested
        </span>
      )}
    </ToggleGroupPrimitive.Root>
  );
}

export { SegmentedControl };
