import { useSuspenseQueries } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Skeleton } from "@/components/ui/skeleton";
import { DashboardCard, tileLinkClass } from "@/features/dashboard/DashboardCard";
import { formatRelative } from "@/lib/format";
import { unreadCountOptions, unreadLatestOptions } from "./unread";

/** D02 loading: the title row and three two-line items. */
export function UnreadNotificationsSkeleton() {
  const widths = [
    ["w-[45%]", "w-[90%]"],
    ["w-[55%]", "w-[75%]"],
    ["w-[40%]", "w-[85%]"],
  ];
  return (
    <DashboardCard title="Unread notifications" variant="label" loading>
      <ul className="flex flex-col gap-2.5">
        {widths.map(([title, message]) => (
          <li key={title} className="flex flex-col gap-1.5">
            <Skeleton className={`h-4 ${title}`} />
            <Skeleton className={`h-4 ${message}`} />
          </li>
        ))}
      </ul>
    </DashboardCard>
  );
}

/** The 20px count pill of the nav badge (bundle.css .ep-count). */
function CountPill({ count }: { count: number }) {
  return (
    <span className="inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-unread px-1.5 text-xs font-semibold tabular-nums text-primary-foreground">
      <span aria-hidden="true">{count > 99 ? "99+" : count}</span>
      <span className="sr-only">
        {count} unread {count === 1 ? "notification" : "notifications"}
      </span>
    </span>
  );
}

/** D02: the unread count as a pill and the three latest unread notifications. */
export function UnreadNotificationsTile() {
  const [{ data: unread }, { data: latest }] = useSuspenseQueries({
    queries: [unreadCountOptions, unreadLatestOptions],
  });
  const count = unread.count;

  if (count === 0) {
    return (
      <DashboardCard title="Unread notifications" variant="label">
        <p className="font-medium">No notifications</p>
        <p className="text-small text-muted-foreground">
          Limit prices reached, label changes and failed updates show up here.
        </p>
      </DashboardCard>
    );
  }
  return (
    <DashboardCard title="Unread notifications" variant="label" aside={<CountPill count={count} />}>
      <ul className="flex flex-col gap-2.5">
        {latest.items.map((notification) => (
          <li key={notification.id} className="grid grid-cols-[8px_1fr_auto] items-start gap-2">
            <span aria-hidden="true" className="mt-1.5 size-2 rounded-full bg-unread" />
            <div className="min-w-0 text-small">
              <b className="block font-semibold">{notification.title}</b>
              <span className="text-muted-foreground">{notification.message}</span>
            </div>
            <span className="whitespace-nowrap text-small text-muted-foreground">
              {formatRelative(notification.created_at)}
            </span>
          </li>
        ))}
      </ul>
      <Link to="/notifications" className={`${tileLinkClass} mt-auto`}>
        All notifications
      </Link>
    </DashboardCard>
  );
}
