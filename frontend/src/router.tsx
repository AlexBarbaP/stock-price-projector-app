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
import { requireSession } from "@/features/auth/session";
import { ShellPage } from "@/features/system/ShellPage";

export type RouterContext = { queryClient: QueryClient };

// Code-based routes: few pages, so file-based route generation would be overhead.
const rootRoute = createRootRouteWithContext<RouterContext>()({ component: Outlet });

// Every page except Login and Register sits under this layout and needs a session.
// Without one the visit goes to Login, which sends a first visit on to Register.
const authenticatedRoute = createRoute({
  getParentRoute: () => rootRoute,
  id: "authenticated",
  beforeLoad: ({ context, location }) => requireSession(context.queryClient, location.href),
  component: Outlet,
});

const indexRoute = createRoute({
  getParentRoute: () => authenticatedRoute,
  path: "/",
  component: ShellPage,
});

const registerRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/register",
  beforeLoad: async () => {
    if ((await registrationOpen()) === false) throw redirect({ to: "/login" });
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
  beforeLoad: async () => {
    if ((await registrationOpen()) === true) throw redirect({ to: "/register" });
  },
  component: function LoginRoute() {
    const { redirect: target, expired } = loginRoute.useSearch();
    return <LoginPage redirect={target} expired={expired} />;
  },
});

const routeTree = rootRoute.addChildren([
  authenticatedRoute.addChildren([indexRoute]),
  registerRoute,
  loginRoute,
]);

export function createAppRouter(history?: RouterHistory) {
  // The query client is supplied by `App` through `RouterProvider`'s context.
  return createRouter({ routeTree, history, context: { queryClient: undefined! } });
}

export const router = createAppRouter();

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
