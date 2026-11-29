import { QueryClient } from "@tanstack/react-query";
import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";
import { requireSession, SESSION_STALE_MS } from "./session";

const json = (body: unknown, status = 200, type = "application/json") =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": type } });

type Handler = (request: Request) => Response | Promise<Response>;

function stubApi(routes: Record<string, Handler>) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = input instanceof Request ? input : new Request(String(input), init);
    const key = `${request.method} ${new URL(request.url).pathname}`;
    const handler = routes[key];
    if (!handler) throw new Error(`unexpected request ${key}`);
    return handler(request);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

const problemBody = (status: number) => ({
  type: "about:blank",
  title: "Problem",
  status,
  detail: "Nope.",
  instance: "/x",
});

const closed = { "GET /api/v1/auth/registration": () => json({ open: false }) };

describe("unauthorized detection", () => {
  it("redirects to Login on a 401 that is not a problem document", async () => {
    stubApi({
      ...closed,
      "GET /api/v1/auth/session": () => new Response("gateway says no", { status: 401 }),
    });
    const router = createAppRouter(createMemoryHistory({ initialEntries: ["/"] }));
    render(<App router={router} />);

    expect(await screen.findByRole("heading", { name: "Log in" })).toBeVisible();
    expect(router.state.location.pathname).toBe("/login");
  });

  it("redirects on an HTTP 401 whose problem body says another status", async () => {
    stubApi({
      ...closed,
      "GET /api/v1/auth/session": () => json(problemBody(500), 401, "application/problem+json"),
    });
    const router = createAppRouter(createMemoryHistory({ initialEntries: ["/"] }));
    render(<App router={router} />);

    expect(await screen.findByRole("heading", { name: "Log in" })).toBeVisible();
  });

  it("does not treat an HTTP 500 with a 401 problem body as an expired session", async () => {
    stubApi({
      "GET /api/v1/auth/session": () => json(problemBody(401), 500, "application/problem+json"),
    });
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });

    await expect(requireSession(queryClient, "/")).rejects.not.toHaveProperty("options");
  });
});

describe("session freshness", () => {
  afterEach(() => vi.useRealTimers());

  it("reuses a fresh session and revalidates a stale one", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    let live = true;
    const fetchMock = stubApi({
      "GET /api/v1/auth/session": () =>
        live
          ? json({ identifier: "owner" })
          : json(problemBody(401), 401, "application/problem+json"),
    });
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });

    await requireSession(queryClient, "/");
    live = false;
    await requireSession(queryClient, "/");
    expect(fetchMock).toHaveBeenCalledOnce();

    vi.setSystemTime(Date.now() + SESSION_STALE_MS + 1);
    await expect(requireSession(queryClient, "/")).rejects.toMatchObject({
      options: { to: "/login" },
    });
  });
});

describe("expiry notice on navigation", () => {
  afterEach(() => vi.useRealTimers());

  it("flags expired when a cached session is revalidated and refused", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    let live = true;
    stubApi({
      "GET /api/v1/auth/session": () =>
        live
          ? json({ identifier: "owner" })
          : json(problemBody(401), 401, "application/problem+json"),
    });
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });

    await requireSession(queryClient, "/");
    live = false;
    vi.setSystemTime(Date.now() + SESSION_STALE_MS + 1);

    await expect(requireSession(queryClient, "/x")).rejects.toMatchObject({
      options: { to: "/login", search: { redirect: "/x", expired: true } },
    });
  });

  it("does not flag expired on a direct visit without a cached session", async () => {
    stubApi({
      "GET /api/v1/auth/session": () => json(problemBody(401), 401, "application/problem+json"),
    });
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });

    await expect(requireSession(queryClient, "/x")).rejects.toMatchObject({
      options: { to: "/login", search: { redirect: "/x", expired: false } },
    });
  });
});

describe("router", () => {
  it("carries its own query client, so it works outside App", () => {
    const router = createAppRouter();

    expect(router.options.context.queryClient).toBeInstanceOf(QueryClient);
  });

  it("serves the nav paths: every nav item is a route", async () => {
    const { navItems } = await import("@/features/shell/nav");
    const router = createAppRouter();
    const paths = Object.keys(router.routesByPath);

    for (const item of navItems) expect(paths).toContain(item.to);
  });
});

describe("Log out with an expired session", () => {
  it("settles on Login in one navigation, without the expiry notice", async () => {
    const expired = () => json(problemBody(401), 401, "application/problem+json");
    let live = true;
    stubApi({
      ...closed,
      "GET /api/v1/auth/session": () => (live ? json({ identifier: "owner" }) : expired()),
      "GET /api/v1/system/status": () =>
        live ? json({ status: "ok", database: "ready" }) : expired(),
      "POST /api/v1/auth/logout": () => {
        live = false;
        return expired();
      },
    });
    const router = createAppRouter(createMemoryHistory({ initialEntries: ["/"] }));
    render(<App router={router} />);
    await screen.findByRole("heading", { level: 1, name: "Dashboard" });
    const navigations: string[] = [];
    router.subscribe("onResolved", ({ toLocation }) => navigations.push(toLocation.href));

    fireEvent.click(screen.getByRole("button", { name: "Log out" }));

    expect(await screen.findByRole("heading", { name: "Log in" })).toBeVisible();
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(navigations).toHaveLength(1);
    expect(router.state.location.pathname).toBe("/login");
    expect(router.state.location.search.expired).toBe(false);
    expect(screen.queryByText(/session expired/i)).toBeNull();
  });
});
