import { useUnreadCount } from "./unread";

/** Unread count next to the Notifications nav item; hidden at 0, capped at "99+". */
export function UnreadBadge() {
  const { data } = useUnreadCount();
  const count = data?.count ?? 0;
  if (count <= 0) return null;
  return (
    <span
      aria-label={`${count} unread notifications`}
      className="rounded-full bg-primary px-2 py-0.5 text-xs font-semibold text-primary-foreground"
    >
      {count > 99 ? "99+" : count}
    </span>
  );
}
