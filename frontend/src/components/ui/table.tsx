import * as React from "react";
import { cn } from "@/lib/utils";

type Align = "left" | "right" | "center";
const ALIGN: Record<Align, string> = {
  left: "text-left",
  right: "text-right",
  center: "text-center",
};

type TableProps = Omit<React.ComponentProps<"table">, "title"> & {
  /** The title bar above the table; it names the table. */
  title?: React.ReactNode;
  /** "section" is the 18px heading in a 52px bar (Wallet cards); "card" the 14px default. */
  titleSize?: "card" | "section";
  /** The title's heading level: h3 for a table inside a card that has its own h2. */
  titleAs?: "h2" | "h3";
  /** False for a status line ("3 listings for …") that is a label, not a section heading. */
  titleIsHeading?: boolean;
  /** Toolbar content on the right of the title bar (filters, DataAgeBadge, a small button). */
  actions?: React.ReactNode;
  /** A band under the title bar on the card fill (the Transactions filters). */
  toolbar?: React.ReactNode;
  /** Inside the card under the table: "Load more", a filtered-empty state, an error. */
  below?: React.ReactNode;
  /** Shown in place of the table (a state with nothing to list); the title bar stays. */
  empty?: React.ReactNode;
  /** error: an error border and an error-tinted title bar (the Import's unreadable rows). */
  tone?: "default" | "error";
  /** Inside a card that already frames it: no border or rounding, no rule under the last row. */
  bare?: boolean;
};

/**
 * D00 Table (shadcn Table, bundle.css .ep-table): an optional title bar, a muted header row,
 * compact 40px rows in 13px text with tabular numerals, and a totals row in TableFooter. Totals
 * come from the API, never summed here.
 */
function Table({
  className,
  title,
  titleIsHeading = true,
  titleAs: TitleHeading = "h2",
  titleSize = "card",
  actions,
  toolbar,
  below,
  empty,
  bare = false,
  tone = "default",
  children,
  ...props
}: TableProps) {
  const titleId = React.useId();
  const hasTitle = title !== undefined;
  const titleClass = titleSize === "section" ? "text-section-title" : "text-card-title";
  return (
    <div
      data-slot="table-container"
      data-tone={tone === "error" ? "error" : undefined}
      className={cn(
        "w-full min-w-0",
        !bare && "rounded-lg border border-border bg-card",
        tone === "error" && "border-status-error-border",
      )}
    >
      {(hasTitle || actions) && (
        <div
          className={cn(
            "flex flex-wrap items-center justify-between gap-2 border-b border-border p-3",
            titleSize === "section" && "min-h-[52px]",
            tone === "error" &&
              "rounded-t-lg border-status-error-border bg-status-error-subtle text-status-error-text",
          )}
        >
          {hasTitle &&
            (titleIsHeading ? (
              <TitleHeading id={titleId} className={titleClass}>
                {title}
              </TitleHeading>
            ) : (
              <span id={titleId} className={titleClass}>
                {title}
              </span>
            ))}
          {actions && <div className="ml-auto flex items-center gap-2">{actions}</div>}
        </div>
      )}
      {toolbar && (
        <div
          data-slot="table-toolbar"
          className="flex flex-wrap items-center gap-2 border-b border-border bg-card p-3"
        >
          {toolbar}
        </div>
      )}
      {/* Only the table scrolls sideways, so a toolbar's popover is never clipped. */}
      {empty !== undefined ? (
        empty
      ) : (
        <div data-slot="table-scroll" className="w-full overflow-x-auto last:rounded-b-lg">
          <table
            data-slot="table"
            aria-labelledby={hasTitle ? titleId : undefined}
            className={cn(
              "tnum w-full border-collapse text-small",
              bare && "[&_tbody_tr:last-child_td]:border-b-0",
              className,
            )}
            {...props}
          >
            {children}
          </table>
        </div>
      )}
      {below}
    </div>
  );
}

function TableHeader({ className, ...props }: React.ComponentProps<"thead">) {
  return <thead data-slot="table-header" className={className} {...props} />;
}

function TableBody({ className, ...props }: React.ComponentProps<"tbody">) {
  return (
    <tbody data-slot="table-body" className={cn("[&>tr:hover]:bg-accent", className)} {...props} />
  );
}

/** The totals row: muted fill, semibold, a 2px input rule above. */
function TableFooter({ className, ...props }: React.ComponentProps<"tfoot">) {
  return (
    <tfoot
      data-slot="table-footer"
      className={cn(
        "bg-muted font-semibold [&_td]:border-t-2 [&_td]:border-b-0 [&_td]:border-t-input",
        className,
      )}
      {...props}
    />
  );
}

/** "current" marks the current plan month (left bar); "target" the target-source row (top rule). */
type Emphasis = "current" | "target";
const EMPHASIS: Record<Emphasis, string> = {
  current: "bg-target-source-subtle [&>td:first-child]:shadow-[inset_3px_0_0_var(--primary)]",
  target: "bg-target-source-subtle font-semibold [&>td]:border-t-2 [&>td]:border-t-target-source",
};

function TableRow({
  className,
  emphasis,
  ...props
}: React.ComponentProps<"tr"> & { emphasis?: Emphasis }) {
  return (
    <tr
      data-slot="table-row"
      data-emphasis={emphasis}
      className={cn(emphasis && EMPHASIS[emphasis], className)}
      {...props}
    />
  );
}

function TableHead({
  className,
  align = "left",
  scope = "col",
  ...props
}: Omit<React.ComponentProps<"th">, "align"> & { align?: Align }) {
  return (
    <th
      data-slot="table-head"
      scope={scope}
      className={cn(
        "h-9 border-b border-border bg-muted px-3 text-caption font-medium tracking-normal whitespace-nowrap text-muted-foreground aria-[sort=ascending]:text-foreground aria-[sort=descending]:text-foreground",
        ALIGN[align],
        className,
      )}
      {...props}
    />
  );
}

function TableCell({
  className,
  align = "left",
  ...props
}: Omit<React.ComponentProps<"td">, "align"> & { align?: Align }) {
  return (
    <td
      data-slot="table-cell"
      className={cn(
        "h-table-row-height border-b border-border px-3 whitespace-nowrap",
        ALIGN[align],
        className,
      )}
      {...props}
    />
  );
}

export { Table, TableHeader, TableBody, TableFooter, TableRow, TableHead, TableCell };
