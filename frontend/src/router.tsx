import type { QueryClient } from "@tanstack/react-query";
import {
  createRootRouteWithContext,
  createRoute,
  createRouter,
  Outlet,
  redirect,
  type RouterHistory,
} from "@tanstack/react-router";
import { LoginPage } from "@/features/auth/LoginPage";
import { RegisterPage } from "@/features/auth/RegisterPage";
import { registrationOpen } from "@/features/auth/registration";
import { createQueryClient, requireSession } from "@/features/auth/session";
import { Box3Page } from "@/features/box3/Box3Page";
import { ImportPage } from "@/features/import/ImportPage";
import { DashboardPage } from "@/features/dashboard/DashboardPage";
import { AppShell } from "@/features/shell/AppShell";
import { WithdrawalPlanPage } from "@/features/withdrawal/WithdrawalPlanPage";
import { NotificationsPage } from "@/features/notifications/NotificationsPage";
import { SymbolPage } from "@/features/marketdata/SymbolPage";
import { SymbolsPage } from "@/features/marketdata/SymbolsPage";
import { SettingsPage } from "@/features/settings/SettingsPage";
import { WalletPage } from "@/features/wallet/WalletPage";
import { validateTransactionSearch } from "@/features/wallet/transactions";

export type RouterContext = { queryClient: QueryClient };

// Code-based routes: few pages, so file-based route generation would be overhead.
const rootRoute = createRootRouteWithContext<RouterContext>()({ component: Outlet });

// Every page except Login and Register sits under this layout and needs a session.
// Without one the visit goes to Login, which sends a first visit on to Register.
const authenticatedRoute = createRoute({
  getParentRoute: () => rootRoute,
  id: "authenticated",
  beforeLoad: ({ context, location }) => requireSession(context.queryClient, location.href),
  component: AppShell,
});

const indexRoute = createRoute({
  getParentRoute: () => authenticatedRoute,
  path: "/",
  component: DashboardPage,
});

const withdrawalPlanRoute = createRoute({
  getParentRoute: () => authenticatedRoute,
  path: "/withdrawal-plan",
  // `view=next-year` opens the Next-year preview; absent means this year (it never goes stale).
  validateSearch: (search: Record<string, unknown>): { view?: "next-year" } => ({
    view: search.view === "next-year" ? "next-year" : undefined,
  }),
  component: function WithdrawalPlanRoute() {
    const { view } = withdrawalPlanRoute.useSearch();
    const navigate = withdrawalPlanRoute.useNavigate();
    return (
      <WithdrawalPlanPage
        view={view}
        onViewChange={(next) => void navigate({ search: { view: next } })}
      />
    );
  },
});

const walletRoute = createRoute({
  getParentRoute: () => authenticatedRoute,
  path: "/wallet",
  validateSearch: validateTransactionSearch,
  component: function WalletRoute() {
    const search = walletRoute.useSearch();
    const navigate = walletRoute.useNavigate();
    return (
      <WalletPage search={search} onSearchChange={(update) => void navigate({ search: update })} />
    );
  },
});

const box3Route = createRoute({
  getParentRoute: () => authenticatedRoute,
  path: "/box3",
  validateSearch: (search: Record<string, unknown>): { year?: number } => {
    const year = Number(search.year);
    // Only the lower bound is judged here; the page checks the upper one against the API's last
    // year, and opens on the API's current year when there is none. `year: undefined` (not `{}`)
    // so the router's merge of the raw search cannot keep a refused year.
    return { year: Number.isInteger(year) && year >= 2000 ? year : undefined };
  },
  component: function Box3Route() {
    const { year } = box3Route.useSearch();
    const navigate = box3Route.useNavigate();
    return (
      <Box3Page year={year} onYearChange={(next) => void navigate({ search: { year: next } })} />
    );
  },
});

const importRoute = createRoute({
  getParentRoute: () => authenticatedRoute,
  path: "/import",
  component: ImportPage,
});

const notificationsRoute = createRoute({
  getParentRoute: () => authenticatedRoute,
  path: "/notifications",
  component: NotificationsPage,
});

const symbolsRoute = createRoute({
  getParentRoute: () => authenticatedRoute,
  path: "/symbols",
  // `q` prefills the search (the Import sends the ISIN of a product it could not match).
  validateSearch: (search: Record<string, unknown>): { q?: string } => ({
    q: typeof search.q === "string" && search.q.trim() !== "" ? search.q : undefined,
  }),
  component: function SymbolsRoute() {
    const { q } = symbolsRoute.useSearch();
    return <SymbolsPage initialQuery={q} />;
  },
});

const symbolRoute = createRoute({
  getParentRoute: () => authenticatedRoute,
  path: "/symbols/$symbolId",
  component: SymbolPage,
});

const settingsRoute = createRoute({
  getParentRoute: () => authenticatedRoute,
  path: "/settings",
  validateSearch: (search: Record<string, unknown>): { section?: string } => ({
    section: typeof search.section === "string" ? search.section : undefined,
  }),
  component: function SettingsRoute() {
    return <SettingsPage section={settingsRoute.useSearch().section} />;
  },
});

const registerRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/register",
  beforeLoad: async ({ context }) => {
    if ((await registrationOpen(context.queryClient)) === false) throw redirect({ to: "/login" });
  },
  component: RegisterPage,
});

type LoginSearch = { redirect?: string; expired?: boolean };

const loginRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/login",
  validateSearch: (search: Record<string, unknown>): LoginSearch => ({
    redirect: typeof search.redirect === "string" ? search.redirect : undefined,
    expired: search.expired === 1 || search.expired === "1" || search.expired === true,
  }),
  // No account yet: there is nothing to log in to.
  beforeLoad: async ({ context }) => {
    if ((await registrationOpen(context.queryClient)) === true) throw redirect({ to: "/register" });
  },
  component: function LoginRoute() {
    const { redirect: target, expired } = loginRoute.useSearch();
    return <LoginPage redirect={target} expired={expired} />;
  },
});

const routeTree = rootRoute.addChildren([
  authenticatedRoute.addChildren([
    indexRoute,
    walletRoute,
    box3Route,
    withdrawalPlanRoute,
    importRoute,
    notificationsRoute,
    symbolsRoute,
    symbolRoute,
    settingsRoute,
  ]),
  registerRoute,
  loginRoute,
]);

export function createAppRouter(history?: RouterHistory) {
  // Each router owns its query client (its 401 handling needs the router), so it is safe
  // to use on its own; `App` provides that same client to the React tree.
  const queryClient = createQueryClient(() => router);
  const router = createRouter({ routeTree, history, context: { queryClient } });
  return router;
}

export const router = createAppRouter();

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
