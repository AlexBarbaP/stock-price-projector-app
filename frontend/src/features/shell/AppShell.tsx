import { useQuery } from "@tanstack/react-query";
import { Link, Outlet, useRouterState } from "@tanstack/react-router";
import { getSessionOptions } from "@/api/generated/@tanstack/react-query.gen";
import { Wordmark } from "@/components/Wordmark";
import { Badge } from "@/components/ui/badge";
import { LogOutButton } from "@/features/auth/LogOutButton";
import { UnreadBadge } from "@/features/notifications/UnreadBadge";
import { isCurrent, navItems, searchSymbolsItem, type NavItem } from "./nav";
import { navRow } from "@/components/navRow";

function NavLink({ item, pathname }: { item: NavItem; pathname: string }) {
  const Icon = item.icon;
  return (
    <Link
      to={item.to}
      aria-current={isCurrent(item, pathname) ? "page" : undefined}
      className={navRow}
    >
      <Icon aria-hidden="true" />
      {item.label}
      {item.id === "notifications" && <UnreadBadge />}
      {item.status === "coming-soon" && (
        <Badge variant="outline" className="ml-auto">
          Coming soon
        </Badge>
      )}
    </Link>
  );
}

/** Layout of every signed-in page: the 240px sidebar (D00 shell) and the content column. */
export function AppShell() {
  const { data: session } = useQuery(getSessionOptions());
  const pathname = useRouterState({ select: (state) => state.location.pathname });
  return (
    <div className="flex min-h-screen bg-background">
      <nav
        aria-label="Main"
        className="sticky top-0 flex h-screen w-sidebar-width shrink-0 flex-col gap-1 border-r border-sidebar-border bg-sidebar px-3 py-4 text-sidebar-foreground"
      >
        <Wordmark className="px-3 pt-1 pb-4" />
        <ul className="flex flex-col gap-0.5">
          {navItems.map((item) => (
            <li key={item.id}>
              <NavLink item={item} pathname={pathname} />
            </li>
          ))}
        </ul>
        <div
          role="group"
          aria-label="Account"
          className="mt-auto flex flex-col gap-0.5 border-t border-sidebar-border pt-3"
        >
          <NavLink item={searchSymbolsItem} pathname={pathname} />
          {session && (
            <p
              className="truncate px-3 py-1 text-small text-muted-foreground"
              title={session.identifier}
            >
              {session.identifier}
            </p>
          )}
          <LogOutButton />
        </div>
      </nav>
      <main className="mx-auto flex w-full min-w-0 max-w-content-max flex-col px-8 pt-6 pb-8">
        <Outlet />
      </main>
    </div>
  );
}
