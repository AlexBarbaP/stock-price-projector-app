import { createRootRoute, createRoute, createRouter, Outlet } from "@tanstack/react-router";
import { ShellPage } from "@/features/system/ShellPage";

// Code-based routes: one page for now, so file-based route generation would be overhead.
const rootRoute = createRootRoute({ component: Outlet });
const indexRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/",
  component: ShellPage,
});

export const router = createRouter({ routeTree: rootRoute.addChildren([indexRoute]) });

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
