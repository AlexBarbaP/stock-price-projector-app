import { useUnreadCount } from "./unread";

/** Unread count next to the Notifications nav item; hidden at 0, capped at "99+" (bundle.css .ep-count). */
export function UnreadBadge() {
  const { data } = useUnreadCount();
  const count = data?.count ?? 0;
  if (count <= 0) return null;
  return (
    <span className="ml-auto inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-unread px-1.5 text-xs font-semibold tabular-nums text-primary-foreground">
      <span aria-hidden="true">{count > 99 ? "99+" : count}</span>
      <span className="sr-only">
        {count} unread {count === 1 ? "notification" : "notifications"}
      </span>
    </span>
  );
}
