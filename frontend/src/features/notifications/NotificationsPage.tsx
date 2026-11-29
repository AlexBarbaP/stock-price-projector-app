import {
  useInfiniteQuery,
  useMutation,
  useQueryClient,
  type QueryKey,
} from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Bell, Check, CheckCheck } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { NotificationView } from "@/api/generated";
import {
  getUnreadNotificationCountQueryKey,
  listNotificationsInfiniteOptions,
  markAllNotificationsReadMutation,
  markNotificationReadMutation,
} from "@/api/generated/@tanstack/react-query.gen";
import { EmptyState } from "@/components/EmptyState";
import { LoadMoreButton } from "@/components/LoadMoreButton";
import { PageHeader } from "@/components/PageHeader";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { SegmentedControl } from "@/components/ui/segmented-control";
import { Skeleton } from "@/components/ui/skeleton";
import { formatDateTimeWithYear, formatRelative } from "@/lib/format";
import { useUnreadCount } from "./unread";
import { kindStyle } from "./kinds";
import { notificationLink, notificationLinkLabel } from "./links";

type Filter = "all" | "unread";

function isListKey(key: QueryKey): boolean {
  const head = key[0];
  return (
    typeof head === "object" && head !== null && "_id" in head && head._id === "listNotifications"
  );
}

const ROW =
  "grid grid-cols-[12px_32px_1fr_auto] items-start gap-3 border-b border-border px-5 py-4 last:border-b-0";

function SkeletonRows() {
  return (
    <ul aria-label="Loading notifications" aria-busy="true">
      {[0, 1, 2].map((n) => (
        <li key={n} className={ROW}>
          <span />
          <Skeleton className="size-8 rounded-md" />
          <div className="flex flex-col gap-2">
            <Skeleton className="h-4 w-1/3" />
            <Skeleton className="h-3.5 w-2/3" />
          </div>
          <Skeleton className="h-3 w-12" />
        </li>
      ))}
    </ul>
  );
}

/** The message with the error reference set in mono (.ep-mono) where the message quotes it. */
function MessageText({ message, reference }: { message: string; reference: string | null }) {
  const at = reference ? message.indexOf(reference) : -1;
  if (!reference || at < 0) return message;
  return (
    <>
      {message.slice(0, at)}
      <span className="text-mono">{reference}</span>
      {message.slice(at + reference.length)}
    </>
  );
}

function CopyReference({ reference }: { reference: string }) {
  const [copied, setCopied] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  // The "Copied" label must not fire a state update after the row is gone.
  useEffect(() => () => clearTimeout(timer.current), []);
  return (
    <Button
      variant="link"
      size="sm"
      onClick={() => {
        // A refused clipboard (no permission, insecure context) leaves the label as it was.
        navigator.clipboard.writeText(reference).then(
          () => {
            setCopied(true);
            clearTimeout(timer.current);
            timer.current = setTimeout(() => setCopied(false), 2000);
          },
          () => {},
        );
      }}
    >
      {copied ? "Copied" : "Copy reference"}
    </Button>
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
    <li className={unread ? `${ROW} ${style.frame}` : ROW}>
      <span>
        {unread && (
          <span
            role="img"
            aria-label="Unread"
            className="mt-3 block size-2 rounded-full bg-unread"
          />
        )}
      </span>
      <span
        data-testid={`kind-${style.key}`}
        role="img"
        aria-label={style.label}
        className={`flex size-8 items-center justify-center rounded-md ${style.tone}`}
      >
        <Icon className="size-4" aria-hidden />
      </span>
      <div className="min-w-0">
        <b className={`block text-body ${unread ? "font-semibold" : "font-medium"}`}>
          {notification.title}
        </b>
        <p className="mt-0.5 mb-1.5 text-small text-muted-foreground">
          <MessageText message={notification.message} reference={notification.reference} />
        </p>
        {notification.reference && <CopyReference reference={notification.reference} />}
        {target && (
          <Link
            {...target}
            className="block text-small text-primary underline hover:text-foreground"
          >
            {notificationLinkLabel(notification.link)}
          </Link>
        )}
      </div>
      <div className="flex flex-col items-end gap-1">
        <time
          dateTime={notification.created_at}
          title={formatDateTimeWithYear(notification.created_at)}
          className="text-caption whitespace-nowrap text-muted-foreground"
        >
          {formatRelative(notification.created_at)}
        </time>
        {notification.occurrences > 1 && (
          <span className="text-caption text-muted-foreground">
            {notification.occurrences} times
          </span>
        )}
        {unread && (
          <Button
            variant="ghost"
            size="sm"
            disabled={pending}
            onClick={() => onMarkRead(notification.id)}
          >
            Mark as read
          </Button>
        )}
      </div>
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
  const unreadCount = useUnreadCount();
  const refresh = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ predicate: (query) => isListKey(query.queryKey) }),
      queryClient.invalidateQueries({ queryKey: getUnreadNotificationCountQueryKey() }),
    ]);
  };
  const markRead = useMutation({ ...markNotificationReadMutation(), onSuccess: refresh });
  const markAll = useMutation({ ...markAllNotificationsReadMutation(), onSuccess: refresh });

  const items = list.data?.pages.flatMap((page) => page.items) ?? [];
  const unread = unreadCount.data?.count;
  const cardName = filter === "unread" ? "Unread notifications" : "Notifications list";

  return (
    <>
      <PageHeader
        title="Notifications"
        meta={
          <>
            {unread !== undefined && (
              <>
                <span className="tnum">{unread} unread</span>
                <span aria-hidden="true">·</span>
              </>
            )}
            <span>
              Nothing is sent outside the app. This list is the only place notifications appear.
            </span>
          </>
        }
        actions={
          <Button
            variant="outline"
            disabled={markAll.isPending || unreadCount.isPending || unread === 0}
            onClick={() => markAll.mutate({})}
          >
            <CheckCheck aria-hidden="true" />
            Mark all as read
          </Button>
        }
      />
      <div className="flex flex-col gap-6">
        <div className="flex items-center justify-between gap-3">
          <SegmentedControl
            aria-label="Filter notifications"
            value={filter}
            onValueChange={setFilter}
            options={[
              { value: "all", label: "All" },
              {
                value: "unread",
                label: (
                  <>
                    Unread
                    {unread !== undefined && (
                      <>
                        {" "}
                        <span className="tnum">({unread})</span>
                      </>
                    )}
                  </>
                ),
              },
            ]}
          />
          <span className="text-small text-muted-foreground">Newest first</span>
        </div>
        {list.isError && <Alert tone="error">Could not load notifications.</Alert>}
        {!list.isError && (
          <Card aria-label={cardName}>
            {list.isPending && <SkeletonRows />}
            {list.isSuccess && items.length === 0 && (
              <EmptyState
                icon={filter === "unread" ? Check : Bell}
                title={filter === "unread" ? "You're all caught up" : "No notifications"}
                description={
                  filter === "unread"
                    ? "No unread notifications. Read ones are still under All."
                    : "Messages from the app appear here."
                }
                actions={
                  filter === "unread" && (
                    <Button variant="outline" onClick={() => setFilter("all")}>
                      Show all notifications
                    </Button>
                  )
                }
              />
            )}
            {items.length > 0 && (
              <ul>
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
              <div className="border-t border-border px-5 py-3">
                <LoadMoreButton
                  loading={list.isFetchingNextPage}
                  onClick={() => void list.fetchNextPage()}
                />
              </div>
            )}
          </Card>
        )}
      </div>
    </>
  );
}
