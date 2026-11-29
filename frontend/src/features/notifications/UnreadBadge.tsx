import { cn } from "@/lib/utils";
import { useUnreadCount } from "./unread";

/** The 20px count pill (bundle.css .ep-count): capped at "99+", with the full count for screen readers. */
export function UnreadCountPill({ count, className }: { count: number; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-unread px-1.5 text-xs font-semibold tabular-nums text-primary-foreground",
        className,
      )}
    >
      <span aria-hidden="true">{count > 99 ? "99+" : count}</span>
      <span className="sr-only">
        {count} unread {count === 1 ? "notification" : "notifications"}
      </span>
    </span>
  );
}

/** Unread count next to the Notifications nav item; hidden at 0, capped at "99+". */
export function UnreadBadge() {
  const { data } = useUnreadCount();
  const count = data?.count ?? 0;
  if (count <= 0) return null;
  return <UnreadCountPill count={count} className="ml-auto" />;
}
