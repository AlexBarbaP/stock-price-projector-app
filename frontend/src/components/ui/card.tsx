import * as React from "react";
import { cn } from "@/lib/utils";

/**
 * D00 Card (bundle.css .ep-card): a 1px border hairline, shadow-sm, radius-lg. A section element, so
 * a card named with aria-labelledby is a landmark region.
 */
function Card({ className, ...props }: React.ComponentProps<"section">) {
  return (
    <section
      data-slot="card"
      className={cn(
        "flex flex-col rounded-lg border border-border bg-card text-card-foreground shadow-sm",
        className,
      )}
      {...props}
    />
  );
}

/** The title bar (.ep-card-head): title and help line on the left, actions on the right. */
function CardHeader({
  className,
  children,
  actions,
  ...props
}: React.ComponentProps<"div"> & { actions?: React.ReactNode }) {
  return (
    <div
      data-slot="card-header"
      className={cn("flex items-center justify-between gap-3 px-5 pt-4", className)}
      {...props}
    >
      <div className="flex min-w-0 flex-col gap-1">{children}</div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </div>
  );
}

/** section-title (18/28) as an h2 by default; as="h3" gives the smaller card-title (14/20). */
function CardTitle({
  className,
  as: Heading = "h2",
  ...props
}: React.ComponentProps<"h2"> & { as?: "h2" | "h3" }) {
  return (
    <Heading
      data-slot="card-title"
      className={cn(Heading === "h2" ? "text-section-title" : "text-card-title", className)}
      {...props}
    />
  );
}

/** The help line under the title. */
function CardDescription({ className, ...props }: React.ComponentProps<"p">) {
  return (
    <p
      data-slot="card-description"
      className={cn("text-small text-muted-foreground", className)}
      {...props}
    />
  );
}

/** The body (.ep-card-body): 16px top, 20px sides and bottom. */
function CardContent({ className, ...props }: React.ComponentProps<"div">) {
  return <div data-slot="card-content" className={cn("px-5 pt-4 pb-5", className)} {...props} />;
}

export { Card, CardHeader, CardTitle, CardDescription, CardContent };
