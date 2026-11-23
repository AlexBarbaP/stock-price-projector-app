import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { dashboardTiles } from "@/features/dashboard/tiles";
import { settingsSections } from "@/features/settings/sections";
import { createAppRouter } from "@/router";

const json = (body: unknown, status = 200, type = "application/json") =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": type } });

const problem401 = () =>
  json(
    { type: "about:blank", title: "Unauthorized", status: 401, detail: "Authentication required." },
    401,
    "application/problem+json",
  );

type Handler = (request: Request) => Response | Promise<Response>;

function stubApi(routes: Record<string, Handler>) {
  const base: Record<string, Handler> = {
    "GET /api/v1/auth/registration": () => json({ open: false }),
    "GET /api/v1/auth/session": () => json({ identifier: "owner@example.com" }),
    "GET /api/v1/system/status": () => json({ status: "ok", database: "ready" }),
    ...routes,
  };
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = input instanceof Request ? input : new Request(String(input), init);
    const key = `${request.method} ${new URL(request.url).pathname}`;
    const handler = base[key];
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

afterEach(() => {
  dashboardTiles.length = 0;
  settingsSections.splice(1);
});

describe("navigation", () => {
  it("lists all six items, four of them marked coming soon", async () => {
    stubApi({});
    renderAt("/");

    const nav = await screen.findByRole("navigation", { name: "Main" });
    const links = within(nav).getAllByRole("link");
    expect(links.map((link) => link.textContent)).toEqual([
      "Dashboard",
      "WalletComing soon",
      "Withdrawal planComing soon",
      "ImportComing soon",
      "NotificationsComing soon",
      "Settings",
    ]);
    expect(within(nav).getAllByText("Coming soon")).toHaveLength(4);
  });

  it("marks the current page and shows the signed-in identifier", async () => {
    stubApi({});
    renderAt("/settings");

    const nav = await screen.findByRole("navigation", { name: "Main" });
    expect(within(nav).getByRole("link", { name: "Settings" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(within(nav).getByRole("link", { name: "Dashboard" })).not.toHaveAttribute(
      "aria-current",
    );
    expect(await screen.findByText("owner@example.com")).toBeVisible();
  });

  it("keeps Settings active when a section is selected", async () => {
    stubApi({});
    renderAt("/settings?section=account");

    const nav = await screen.findByRole("navigation", { name: "Main" });
    expect(within(nav).getByRole("link", { name: "Settings" })).toHaveAttribute(
      "aria-current",
      "page",
    );
  });

  it.each([
    ["/wallet", "Wallet"],
    ["/withdrawal-plan", "Withdrawal plan"],
    ["/import", "Import"],
    ["/notifications", "Notifications"],
  ])("opens a coming-soon placeholder at %s", async (path, title) => {
    stubApi({});
    renderAt(path);

    expect(await screen.findByRole("heading", { level: 1, name: title })).toBeVisible();
    expect(screen.getByText(/this screen is coming soon/i)).toBeVisible();
  });
});

describe("log out", () => {
  it("calls the API, clears the session and goes to Login", async () => {
    const logOut = vi.fn(() => new Response(null, { status: 204 }));
    stubApi({ "POST /api/v1/auth/logout": logOut });
    const router = renderAt("/");

    fireEvent.click(await screen.findByRole("button", { name: "Log out" }));

    expect(await screen.findByRole("heading", { name: "Log in" })).toBeVisible();
    expect(logOut).toHaveBeenCalledOnce();
    expect(router.state.location.pathname).toBe("/login");
  });

  it("goes to Login once, without the expiry notice, when the session had already expired", async () => {
    stubApi({ "POST /api/v1/auth/logout": problem401 });
    const router = renderAt("/");
    const navigate = vi.spyOn(router, "navigate");

    fireEvent.click(await screen.findByRole("button", { name: "Log out" }));

    expect(await screen.findByRole("heading", { name: "Log in" })).toBeVisible();
    await waitFor(() => expect(router.state.location.pathname).toBe("/login"));
    expect(router.state.location.search).toEqual({ redirect: undefined, expired: false });
    expect(screen.queryByText(/session expired/i)).toBeNull();
    expect(navigate).toHaveBeenCalledTimes(1);
  });
});

describe("landing page", () => {
  it("is the Dashboard after logging in", async () => {
    let live = false;
    stubApi({
      "GET /api/v1/auth/session": () =>
        live ? json({ identifier: "owner@example.com" }) : problem401(),
      "POST /api/v1/auth/login": () => {
        live = true;
        return json({ identifier: "owner@example.com" });
      },
    });
    const router = renderAt("/login");

    fireEvent.change(await screen.findByLabelText("E-mail or username"), {
      target: { value: "owner@example.com" },
    });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "correct horse" } });
    fireEvent.click(screen.getByRole("button", { name: "Log in" }));

    expect(await screen.findByRole("heading", { level: 1, name: "Dashboard" })).toBeVisible();
    expect(router.state.location.pathname).toBe("/");
  });
});
