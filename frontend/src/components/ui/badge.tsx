import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import * as React from "react";
import { cn } from "@/lib/utils";

/**
 * D00 Badge (bundle.css .ep-badge*): one or two words of category or status; the words carry the
 * meaning. outline and secondary are the neutral categories; info, success, warning and error are
 * the status tones. Valuation labels and data age have their own components.
 */
const badgeVariants = cva(
  "tnum inline-flex w-fit shrink-0 items-center gap-1 whitespace-nowrap border font-medium",
  {
    variants: {
      variant: {
        outline: "border-border bg-card text-foreground",
        secondary: "border-transparent bg-secondary text-secondary-foreground",
        info: "border-status-info-border bg-status-info-subtle text-status-info-text",
        success: "border-status-success-border bg-status-success-subtle text-status-success-text",
        warning: "border-status-warning-border bg-status-warning-subtle text-status-warning-text",
        error: "border-status-error-border bg-status-error-subtle text-status-error-text",
      },
      /** chip: the 28px count pill of a card head (bundle.css .chip). */
      size: {
        default: "h-[22px] rounded-sm px-2 text-xs [&_svg]:size-3",
        chip: "h-7 rounded-full px-3 text-[13px] [&_b]:font-semibold [&_svg]:size-3.5",
      },
    },
    defaultVariants: { variant: "outline", size: "default" },
  },
);

function Badge({
  className,
  variant = "outline",
  size = "default",
  asChild = false,
  ...props
}: React.ComponentProps<"span"> & VariantProps<typeof badgeVariants> & { asChild?: boolean }) {
  const Comp = asChild ? Slot : "span";
  return (
    <Comp
      data-slot="badge"
      data-variant={variant}
      className={cn(badgeVariants({ variant, size }), className)}
      {...props}
    />
  );
}

export { Badge, badgeVariants };
