import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

/**
 * The pager-less "Load more" (spec 14 G8): an outline button under a cursor-paginated list. While
 * the next page loads it keeps its place, says "Loading…" and is disabled.
 */
export function LoadMoreButton({
  onClick,
  loading,
  className,
}: {
  onClick: () => void;
  loading: boolean;
  className?: string;
}) {
  return (
    <div className={cn("flex justify-center", className)}>
      <Button variant="outline" size="sm" disabled={loading} onClick={onClick}>
        {loading ? "Loading…" : "Load more"}
      </Button>
    </div>
  );
}
