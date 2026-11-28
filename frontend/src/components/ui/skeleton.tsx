import { cn } from "@/lib/utils";

/**
 * D00 Skeleton (bundle.css .ep-skel): the skeleton fill pulsing to muted, radius-sm, still under
 * prefers-reduced-motion. Hidden from screen readers; set aria-busy on the loading region.
 */
export function Skeleton({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div
      aria-hidden="true"
      data-slot="skeleton"
      className={cn(
        "animate-skeleton rounded-sm bg-skeleton motion-reduce:animate-none",
        className,
      )}
      {...props}
    />
  );
}
