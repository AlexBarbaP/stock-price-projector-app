import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

type EmptyStateProps = {
  /** The lucide icon in the muted tile; left out in the compact form. */
  icon?: LucideIcon;
  /** What is missing: "No transactions yet". */
  title: string;
  /** One sentence: why, and what to do. */
  description?: ReactNode;
  /** One primary and optionally one outline action. */
  actions?: ReactNode;
  /** A filtered table: no icon tile and less padding. */
  compact?: boolean;
  headingLevel?: 2 | 3;
  className?: string;
};

/** D00 EmptyState (bundle.css .ep-empty): in place of a table, chart or tile with nothing yet. */
export function EmptyState({
  icon: Icon,
  title,
  description,
  actions,
  compact = false,
  headingLevel = 2,
  className,
}: EmptyStateProps) {
  const Heading = headingLevel === 2 ? "h2" : "h3";
  return (
    <div
      data-slot="empty-state"
      data-compact={compact ? "true" : undefined}
      className={cn(
        "flex flex-col items-center gap-3 text-center",
        compact ? "px-6 py-8" : "px-6 py-12",
        className,
      )}
    >
      {Icon && !compact && (
        <span
          data-slot="empty-icon"
          aria-hidden="true"
          className="grid size-10 place-items-center rounded-lg bg-muted text-muted-foreground"
        >
          <Icon className="size-5" />
        </span>
      )}
      <Heading className={compact ? "text-card-title" : "text-section-title"}>{title}</Heading>
      {description && <p className="max-w-[420px] text-muted-foreground">{description}</p>}
      {actions && <div className="flex flex-wrap justify-center gap-2">{actions}</div>}
    </div>
  );
}
