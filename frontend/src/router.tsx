import {
  createRootRoute,
  createRoute,
  createRouter,
  Outlet,
  redirect,
  type RouterHistory,
} from "@tanstack/react-router";
import { LoginPage } from "@/features/auth/LoginPage";
import { RegisterPage } from "@/features/auth/RegisterPage";
import { registrationOpen } from "@/features/auth/registration";
import { ShellPage } from "@/features/system/ShellPage";

// Code-based routes: few pages, so file-based route generation would be overhead.
const rootRoute = createRootRoute({ component: Outlet });

const indexRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/",
  // First visit: no account yet, so registering is the only thing to do.
  beforeLoad: async () => {
    if ((await registrationOpen()) === true) throw redirect({ to: "/register" });
  },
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

const routeTree = rootRoute.addChildren([indexRoute, registerRoute, loginRoute]);

export function createAppRouter(history?: RouterHistory) {
  return createRouter({ routeTree, history });
}

export const router = createAppRouter();

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
