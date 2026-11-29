import { createMemoryHistory } from "@tanstack/react-router";
import { render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";

const json = (body: unknown, status = 200, type = "application/json") =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": type } });

const authenticationRequired = (path: string) => () =>
  json(
    {
      type: "about:blank",
      title: "Unauthorized",
      status: 401,
      detail: "Authentication required.",
      instance: path,
    },
    401,
    "application/problem+json",
  );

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

function renderAt(path: string) {
  const router = createAppRouter(createMemoryHistory({ initialEntries: [path] }));
  render(<App router={router} />);
  return router;
}

const closed = { "GET /api/v1/auth/registration": () => json({ open: false }) };
const noSession = { "GET /api/v1/auth/session": authenticationRequired("/api/v1/auth/session") };
const session = { "GET /api/v1/auth/session": () => json({ identifier: "owner" }) };

describe("route guard", () => {
  it("sends a visit without a session to Login with the page as the redirect target", async () => {
    stubApi({ ...closed, ...noSession });
    const router = renderAt("/?tab=1");

    expect(await screen.findByRole("heading", { name: "Log in" })).toBeVisible();
    expect(router.state.location.pathname).toBe("/login");
    expect(router.state.location.search).toEqual({ redirect: "/?tab=1", expired: false });
    expect(screen.queryByText(/session expired/i)).toBeNull();
  });

  it("shows the page when the session is live", async () => {
    stubApi({
      ...closed,
      ...session,
      "GET /api/v1/system/status": () => json({ status: "ok", database: "ready" }),
    });
    const router = renderAt("/");

    expect(await screen.findByRole("heading", { level: 1, name: "Dashboard" })).toBeVisible();
    expect(router.state.location.pathname).toBe("/");
  });

  it("sends the owner to Login with the expiry notice when a call during use gets a 401", async () => {
    stubApi({
      ...closed,
      ...session,
      "GET /api/v1/holdings": authenticationRequired("/api/v1/holdings"),
    });
    const router = renderAt("/?tab=1");

    expect(await screen.findByRole("heading", { name: "Log in" })).toBeVisible();
    expect(screen.getByRole("status")).toHaveTextContent(
      "Your session expired. Log in again to continue.",
    );
    expect(router.state.location.pathname).toBe("/login");
    expect(router.state.location.search).toEqual({ redirect: "/?tab=1", expired: true });
  });

  it("renders Login without a session", async () => {
    stubApi(closed);
    renderAt("/login");

    expect(await screen.findByRole("heading", { name: "Log in" })).toBeVisible();
  });

  it("renders Register without a session", async () => {
    stubApi({ "GET /api/v1/auth/registration": () => json({ open: true }) });
    renderAt("/register");

    expect(await screen.findByRole("heading", { name: "Create your account" })).toBeVisible();
  });
});
