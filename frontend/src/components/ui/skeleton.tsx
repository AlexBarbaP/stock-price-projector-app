import { cn } from "@/lib/utils";

/** D00: a placeholder block while data loads; the page keeps its shape. */
export function Skeleton({ className, ...props }: React.ComponentProps<"div">) {
  return (
    <div aria-hidden className={cn("animate-pulse rounded-md bg-muted", className)} {...props} />
  );
}
