import { useQuery } from "@tanstack/react-query";
import { Link, Outlet } from "@tanstack/react-router";
import { getSessionOptions } from "@/api/generated/@tanstack/react-query.gen";
import { Badge } from "@/components/ui/badge";
import { LogOutButton } from "@/features/auth/LogOutButton";
import { UnreadBadge } from "@/features/notifications/UnreadBadge";
import { navItems } from "./nav";

const focusRing =
  "outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2";

/** Layout of every signed-in page: a side navigation and the page itself. */
export function AppShell() {
  const { data: session } = useQuery(getSessionOptions());
  return (
    <div className="flex min-h-screen bg-background">
      <aside className="flex w-64 shrink-0 flex-col justify-between border-r bg-card p-4">
        <div className="flex flex-col gap-6">
          <p className="px-3 text-sm font-semibold tracking-tight text-primary">
            Stock Price Projector
          </p>
          <nav aria-label="Main">
            <ul className="flex flex-col gap-1">
              {navItems.map((item) => (
                <li key={item.id}>
                  <Link
                    to={item.to}
                    activeOptions={{ exact: true, includeSearch: false }}
                    className={`flex items-center justify-between gap-2 rounded-md px-3 py-2 text-sm font-medium text-muted-foreground hover:bg-muted ${focusRing}`}
                    activeProps={{ className: "bg-secondary text-secondary-foreground" }}
                  >
                    {item.label}
                    {item.id === "notifications" && <UnreadBadge />}
                    {item.status === "coming-soon" && <Badge variant="outline">Coming soon</Badge>}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        </div>
        <div className="flex flex-col gap-3 border-t pt-4">
          {session && (
            <p className="truncate px-3 text-sm text-muted-foreground" title={session.identifier}>
              {session.identifier}
            </p>
          )}
          <LogOutButton />
        </div>
      </aside>
      <main className="mx-auto w-full max-w-6xl p-8">
        <Outlet />
      </main>
    </div>
  );
}
