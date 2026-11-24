import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useEffect } from "react";
import { listNotificationsOptions } from "@/api/generated/@tanstack/react-query.gen";
import type { TileProps } from "@/features/dashboard/tiles";
import { notificationLink } from "./links";
import { unreadCountOptions } from "./unread";

const linkClass = "font-medium text-primary underline-offset-4 hover:underline";

/** D02: the unread count and the three latest unread notifications. */
export function UnreadNotificationsTile({ onHasData }: TileProps) {
  const { data: unread } = useSuspenseQuery(unreadCountOptions);
  const { data: latest } = useSuspenseQuery(
    listNotificationsOptions({ query: { unread: true, limit: 3 } }),
  );
  const count = unread.count;
  useEffect(() => onHasData(count > 0), [onHasData, count]);

  if (count === 0) return <p className="text-sm text-muted-foreground">No unread notifications</p>;
  return (
    <div className="flex flex-col gap-3 text-sm">
      <p className="text-2xl font-semibold">{count} unread</p>
      <ul className="flex flex-col gap-2">
        {latest.items.map((notification) => {
          const target = notificationLink(notification.link);
          return (
            <li key={notification.id}>
              {target ? (
                <Link to={target} className={linkClass}>
                  {notification.title}
                </Link>
              ) : (
                notification.title
              )}
            </li>
          );
        })}
      </ul>
      <Link to="/notifications" className={linkClass}>
        All notifications
      </Link>
    </div>
  );
}
