import {
  useInfiniteQuery,
  useQuery,
  useMutation,
  useQueryClient,
  type QueryKey,
} from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { useState } from "react";
import type { NotificationView } from "@/api/generated";
import {
  getUnreadNotificationCountOptions,
  getUnreadNotificationCountQueryKey,
  listNotificationsInfiniteOptions,
  markAllNotificationsReadMutation,
  markNotificationReadMutation,
} from "@/api/generated/@tanstack/react-query.gen";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { PageHeader } from "@/features/shell/PageHeader";
import { kindStyle } from "./kinds";
import { notificationLink } from "./links";

type Filter = "all" | "unread";

const UNITS: [Intl.RelativeTimeFormatUnit, number][] = [
  ["day", 86_400_000],
  ["hour", 3_600_000],
  ["minute", 60_000],
];

/** "2 days ago" style label; presentation only. */
function relativeTime(iso: string): string {
  const elapsed = Date.now() - new Date(iso).getTime();
  const format = new Intl.RelativeTimeFormat("en", { numeric: "auto" });
  for (const [unit, size] of UNITS) {
    if (Math.abs(elapsed) >= size) return format.format(-Math.round(elapsed / size), unit);
  }
  return "just now";
}

function isListKey(key: QueryKey): boolean {
  const head = key[0];
  return (
    typeof head === "object" && head !== null && "_id" in head && head._id === "listNotifications"
  );
}

function Skeleton() {
  return (
    <ul aria-label="Loading notifications" className="flex animate-pulse flex-col gap-3">
      {[0, 1, 2].map((n) => (
        <li key={n} className="h-16 rounded-md bg-muted" />
      ))}
    </ul>
  );
}

function NotificationItem({
  notification,
  onMarkRead,
  pending,
}: {
  notification: NotificationView;
  onMarkRead: (id: string) => void;
  pending: boolean;
}) {
  const style = kindStyle(notification.kind);
  const Icon = style.icon;
  const unread = notification.read_at === null;
  const target = notificationLink(notification.link);
  return (
    <li
      className={`flex items-start gap-3 rounded-md border p-4 ${
        style.actionable && unread ? "border-destructive/40 bg-destructive/5" : "bg-card"
      }`}
    >
      <span
        data-testid={`kind-${style.key}`}
        role="img"
        aria-label={style.label}
        className={`flex size-8 shrink-0 items-center justify-center rounded-full ${style.tone}`}
      >
        <Icon className="size-4" aria-hidden />
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          {unread && (
            <span role="img" aria-label="Unread" className="size-2 rounded-full bg-primary" />
          )}
          <h2 className={`text-sm ${unread ? "font-semibold" : "font-medium"}`}>
            {notification.title}
          </h2>
          {notification.occurrences > 1 && (
            <span className="text-xs text-muted-foreground">{notification.occurrences} times</span>
          )}
        </div>
        <p className="mt-1 text-sm text-muted-foreground">{notification.message}</p>
        <div className="mt-2 flex items-center gap-4 text-xs text-muted-foreground">
          <time dateTime={notification.created_at}>{relativeTime(notification.created_at)}</time>
          {target && (
            <Link
              to={target}
              className="font-medium text-primary underline-offset-4 hover:underline"
            >
              Open
            </Link>
          )}
        </div>
      </div>
      {unread && (
        <Button
          variant="outline"
          className="h-8 px-3"
          disabled={pending}
          onClick={() => onMarkRead(notification.id)}
        >
          Mark as read
        </Button>
      )}
    </li>
  );
}

/** D03: the notifications list, newest first, with an All / Unread filter. */
export function NotificationsPage() {
  const [filter, setFilter] = useState<Filter>("all");
  const queryClient = useQueryClient();
  const list = useInfiniteQuery({
    ...listNotificationsInfiniteOptions({ query: { unread: filter === "unread" } }),
    // An empty page param (not null): the generated client treats null as an object.
    initialPageParam: {} as { query?: { cursor?: string } } | string | null,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  });
  const unreadCount = useQuery(getUnreadNotificationCountOptions());
  const refresh = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ predicate: (query) => isListKey(query.queryKey) }),
      queryClient.invalidateQueries({ queryKey: getUnreadNotificationCountQueryKey() }),
    ]);
  };
  const markRead = useMutation({ ...markNotificationReadMutation(), onSuccess: refresh });
  const markAll = useMutation({ ...markAllNotificationsReadMutation(), onSuccess: refresh });

  const items = list.data?.pages.flatMap((page) => page.items) ?? [];
  const anyUnread = items.some((n) => n.read_at === null);

  return (
    <>
      <PageHeader
        title="Notifications"
        description="Messages from the app. Nothing is sent outside it."
        actions={
          <Button
            variant="outline"
            disabled={markAll.isPending || !anyUnread}
            onClick={() => markAll.mutate({})}
          >
            Mark all as read
          </Button>
        }
      />
      <div role="tablist" aria-label="Filter" className="mb-4 flex gap-2">
        {(["all", "unread"] as const).map((value) => (
          <Button
            key={value}
            role="tab"
            aria-selected={filter === value}
            variant={filter === value ? "secondary" : "outline"}
            onClick={() => setFilter(value)}
          >
            {value === "all" ? "All" : "Unread"}
            {value === "unread" && unreadCount.data !== undefined && ` (${unreadCount.data.count})`}
          </Button>
        ))}
      </div>
      {list.isPending && <Skeleton />}
      {list.isError && (
        <p role="alert" className="text-sm text-destructive">
          Could not load notifications.
        </p>
      )}
      {list.isSuccess && items.length === 0 && (
        <Card>
          <CardContent>
            <p className="text-sm text-muted-foreground">No notifications</p>
          </CardContent>
        </Card>
      )}
      {items.length > 0 && (
        <ul className="flex flex-col gap-3">
          {items.map((notification) => (
            <NotificationItem
              key={notification.id}
              notification={notification}
              pending={markRead.isPending}
              onMarkRead={(id) => markRead.mutate({ path: { notification_id: id } })}
            />
          ))}
        </ul>
      )}
      {list.hasNextPage && (
        <div className="mt-4 flex justify-center">
          <Button
            variant="outline"
            disabled={list.isFetchingNextPage}
            onClick={() => void list.fetchNextPage()}
          >
            Load more
          </Button>
        </div>
      )}
    </>
  );
}
