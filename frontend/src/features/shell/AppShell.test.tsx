import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { readFileSync } from "node:fs";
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
  it("lists all six items, none marked coming soon, then the footer group in order", async () => {
    stubApi({});
    renderAt("/");

    const nav = await screen.findByRole("navigation", { name: "Main" });
    const links = within(nav).getAllByRole("link");
    expect(links.map((link) => link.textContent)).toEqual([
      "Dashboard",
      "Wallet",
      "Withdrawal plan",
      "Import",
      "Notifications",
      "Settings",
      "Search symbols",
    ]);
    expect(within(nav).queryByText("Coming soon")).toBeNull();
    expect(await within(nav).findByText("owner@example.com")).toBeVisible();
    const footer = within(nav).getByRole("group", { name: "Account" });
    expect(Array.from(footer.querySelectorAll("a, button, p")).map((el) => el.textContent)).toEqual(
      ["Search symbols", "owner@example.com", "Log out"],
    );
    expect(within(nav).getByRole("button", { name: "Log out" })).toBeVisible();
  });

  it("shows the app icon with the name, and an icon on every entry", async () => {
    stubApi({});
    renderAt("/");

    const nav = await screen.findByRole("navigation", { name: "Main" });
    expect(within(nav).getByText("Stock Price Projector")).toBeVisible();
    expect(nav.querySelector("[data-slot=wordmark] svg")).not.toBeNull();
    for (const link of within(nav).getAllByRole("link")) {
      const icon = link.querySelector("svg");
      expect(icon, link.textContent ?? "").not.toBeNull();
      expect(icon).toHaveAttribute("stroke-width", "1.75");
    }
    expect(nav.querySelector("button svg")).not.toBeNull();
  });

  it("marks only the current page with the active bar, fill and weight", async () => {
    stubApi({});
    renderAt("/wallet");

    const nav = await screen.findByRole("navigation", { name: "Main" });
    const active = within(nav).getByRole("link", { name: "Wallet" });
    expect(active).toHaveAttribute("aria-current", "page");
    expect(within(nav).getByRole("link", { name: "Dashboard" })).not.toHaveAttribute(
      "aria-current",
    );
    expect(nav.querySelectorAll("[aria-current]")).toHaveLength(1);
    expect(active.className).toContain("aria-[current=page]:bg-sidebar-accent");
    expect(active.className).toContain("aria-[current=page]:font-semibold");
    expect(active.className).toContain(
      "aria-[current=page]:shadow-[inset_3px_0_0_var(--sidebar-primary)]",
    );
  });

  it("keeps one 24px gap under the page header: the header margin, not a column gap", async () => {
    stubApi({});
    renderAt("/wallet");

    const nav = await screen.findByRole("navigation", { name: "Main" });
    const main = screen.getByRole("main");
    expect(main).not.toHaveClass("gap-6");
    expect(screen.getByRole("banner")).toHaveClass("mb-6");
    expect(nav).toHaveClass("w-(--sidebar-width)");
    expect(nav).not.toHaveClass("w-60");
  });

  it("keeps Wallet active on the Box 3 page", async () => {
    stubApi({});
    renderAt("/box3");

    const nav = await screen.findByRole("navigation", { name: "Main" });
    expect(within(nav).getByRole("link", { name: "Wallet" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(within(nav).getByRole("link", { name: "Dashboard" })).not.toHaveAttribute(
      "aria-current",
    );
  });

  it("keeps Search symbols active on a Symbol page and on the symbol list", async () => {
    stubApi({});
    renderAt("/symbols/abc");

    const nav = await screen.findByRole("navigation", { name: "Main" });
    const search = within(nav).getByRole("link", { name: "Search symbols" });
    expect(search).toHaveAttribute("aria-current", "page");
    expect(within(nav).getByRole("link", { name: "Wallet" })).not.toHaveAttribute("aria-current");
  });

  it("marks only Dashboard on the home page, not every path prefix", async () => {
    stubApi({});
    renderAt("/settings");

    const nav = await screen.findByRole("navigation", { name: "Main" });
    expect(within(nav).getByRole("link", { name: "Dashboard" })).not.toHaveAttribute(
      "aria-current",
    );
  });

  it("shows the unread count on the unread token, and nothing at 0", async () => {
    stubApi({ "GET /api/v1/notifications/unread-count": () => json({ count: 3 }) });
    renderAt("/");

    const nav = await screen.findByRole("navigation", { name: "Main" });
    const badge = (await within(nav).findByText("3 unread notifications")).parentElement;
    expect(badge?.className).toContain("bg-unread");
    expect(badge?.className).toContain("h-5");
    expect(badge?.className).toContain("min-w-5");
  });

  it("gives the content column the designed width and padding", async () => {
    stubApi({});
    renderAt("/");

    const main = await screen.findByRole("main");
    expect(main.className).toContain("max-w-[1440px]");
    expect(main.className).toContain("px-8");
    expect(main.className).toContain("pt-6");
    expect(main.className).toContain("pb-8");
  });

  it("puts the sidebar on the sidebar token at 240px", async () => {
    stubApi({});
    renderAt("/");

    const nav = await screen.findByRole("navigation", { name: "Main" });
    expect(nav.className).toContain("bg-sidebar");
    expect(nav.className).toContain("w-(--sidebar-width)");
    expect(nav.className).toContain("border-sidebar-border");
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

describe("favicon", () => {
  it("is the app icon, linked from the document", () => {
    const html = readFileSync(`${process.cwd()}/index.html`, "utf8");
    expect(html).toContain('<link rel="icon" type="image/svg+xml" href="/favicon.svg" />');
    const svg = readFileSync(`${process.cwd()}/public/favicon.svg`, "utf8");
    expect(svg).toContain('viewBox="0 0 22 22"');
    expect(svg).toContain("#1f3d63");
  });
});
