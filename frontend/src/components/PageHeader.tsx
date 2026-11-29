import { Fragment, type ReactNode } from "react";
import { cn } from "@/lib/utils";

type PageHeaderProps = {
  /** The screen name from the nav, or the entity (the fund name on the Symbol screen). */
  title: string;
  /** Meta nodes in a 13px muted row: counts, an ISIN in mono, exchange · ticker, a DataAgeBadge. */
  meta?: ReactNode;
  /** A status badge on the title's line, after the h1 (the Estimate badge on Box 3). */
  titleAdornment?: ReactNode;
  /** Only for screens below a nav item; the last crumb is the current page. */
  breadcrumb?: ReactNode[];
  /** At most one default button, plus outline or ghost secondaries. */
  actions?: ReactNode;
  className?: string;
};

/**
 * D00 PageHeader (bundle.css .ep-pagehead): breadcrumb, page-title h1 and meta line on the left,
 * actions on the right, bottom-aligned; at least 64px high, 24px above the first section.
 */
export function PageHeader({
  title,
  titleAdornment,
  meta,
  breadcrumb,
  actions,
  className,
}: PageHeaderProps) {
  return (
    <header
      className={cn("mb-6 flex min-h-header-height items-end justify-between gap-4", className)}
    >
      <div className="flex min-w-0 flex-col">
        {breadcrumb && breadcrumb.length > 0 && (
          <nav aria-label="Breadcrumb" className="mb-1">
            <ol className="flex gap-1.5 text-small text-muted-foreground">
              {breadcrumb.map((crumb, i) => {
                const current = i === breadcrumb.length - 1;
                return (
                  <Fragment key={i}>
                    {i > 0 && <li aria-hidden="true">/</li>}
                    <li>{current ? <span aria-current="page">{crumb}</span> : crumb}</li>
                  </Fragment>
                );
              })}
            </ol>
          </nav>
        )}
        {titleAdornment ? (
          <div className="flex items-center gap-3">
            <h1 className="text-page-title">{title}</h1>
            {titleAdornment}
          </div>
        ) : (
          <h1 className="text-page-title">{title}</h1>
        )}
        {meta && (
          <div className="mt-1 flex flex-wrap items-center gap-2 text-small text-muted-foreground">
            {meta}
          </div>
        )}
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </header>
  );
}
