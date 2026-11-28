import * as RadioGroupPrimitive from "@radix-ui/react-radio-group";
import * as React from "react";
import { cn } from "@/lib/utils";

/** D00 RadioGroup (Radix): one choice; arrow keys move it, one tab stop. */
function RadioGroup({
  className,
  ...props
}: React.ComponentProps<typeof RadioGroupPrimitive.Root>) {
  return (
    <RadioGroupPrimitive.Root
      data-slot="radio-group"
      className={cn("grid gap-3", className)}
      {...props}
    />
  );
}

/** The 16px dot (bundle.css .ep-radio .dot): input ring, primary when chosen. */
const dot =
  "grid size-4 shrink-0 place-items-center rounded-full border border-input bg-card group-data-[state=checked]:border-primary";

/** A plain radio button; put it in a label with its text. */
function RadioGroupItem({
  className,
  ...props
}: React.ComponentProps<typeof RadioGroupPrimitive.Item>) {
  return (
    <RadioGroupPrimitive.Item
      data-slot="radio-group-item"
      className={cn("group", dot, "disabled:cursor-not-allowed disabled:opacity-50", className)}
      {...props}
    >
      <RadioGroupPrimitive.Indicator className="size-2 rounded-full bg-primary" />
    </RadioGroupPrimitive.Item>
  );
}

/**
 * A bordered option card (bundle.css .ep-radio) for a choice with an explanation: the selected card
 * has the primary border on target-source-subtle. The title names the radio, the line describes it.
 */
function RadioCard({
  className,
  title,
  description,
  ...props
}: Omit<React.ComponentProps<typeof RadioGroupPrimitive.Item>, "title" | "children"> & {
  title: React.ReactNode;
  description?: React.ReactNode;
}) {
  const id = React.useId();
  return (
    <RadioGroupPrimitive.Item
      data-slot="radio-card"
      aria-labelledby={`${id}-title`}
      aria-describedby={description ? `${id}-description` : undefined}
      className={cn(
        "group flex w-full cursor-pointer items-start gap-3 rounded-md border border-border p-3 text-left disabled:cursor-not-allowed disabled:opacity-50 data-[state=checked]:border-primary data-[state=checked]:bg-target-source-subtle",
        className,
      )}
      {...props}
    >
      <span aria-hidden="true" className={cn(dot, "mt-0.5")}>
        <span className="hidden size-2 rounded-full bg-primary group-data-[state=checked]:block" />
      </span>
      <span className="flex flex-col gap-0.5">
        <span id={`${id}-title`} className="text-body-strong text-foreground">
          {title}
        </span>
        {description && (
          <span id={`${id}-description`} className="text-small text-muted-foreground">
            {description}
          </span>
        )}
      </span>
    </RadioGroupPrimitive.Item>
  );
}

export { RadioGroup, RadioGroupItem, RadioCard };
