import { createMemoryHistory } from "@tanstack/react-router";
import { render, screen, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";
import { dashboardTiles } from "./tiles";

const json = (body: unknown) =>
  new Response(JSON.stringify(body), { headers: { "content-type": "application/json" } });

function renderDashboard() {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = input instanceof Request ? input.url : String(input);
      const path = new URL(url, "http://localhost").pathname;
      if (path === "/api/v1/auth/registration") return json({ open: false });
      if (path === "/api/v1/auth/session") return json({ identifier: "owner@example.com" });
      return json({ status: "ok", database: "ready" });
    }),
  );
  const router = createAppRouter(createMemoryHistory({ initialEntries: ["/"] }));
  render(<App router={router} />);
}

afterEach(() => {
  dashboardTiles.length = 0;
});

describe("Dashboard", () => {
  it("shows the first-run empty state pointing to Import and Settings while no tile is registered", async () => {
    renderDashboard();

    expect(await screen.findByRole("heading", { level: 1, name: "Dashboard" })).toBeVisible();
    expect(screen.getByText("Nothing to show yet")).toBeVisible();
    const main = within(screen.getByRole("main"));
    expect(main.getByRole("link", { name: "Import" })).toHaveAttribute("href", "/import");
    expect(main.getByRole("link", { name: "Settings" })).toHaveAttribute("href", "/settings");
  });

  it("still shows the system status as a small item", async () => {
    renderDashboard();

    expect(await screen.findByText("Backend ready")).toBeVisible();
  });

  it("renders registered tiles in order and drops the empty state", async () => {
    dashboardTiles.push(
      { id: "b", order: 20, title: "Second tile", component: () => <p>second body</p> },
      { id: "a", order: 10, title: "First tile", component: () => <p>first body</p> },
    );
    renderDashboard();

    const titles = await screen.findAllByRole("heading", { level: 2 });
    expect(titles.map((heading) => heading.textContent)).toEqual(["First tile", "Second tile"]);
    expect(screen.getByText("first body")).toBeVisible();
    expect(screen.queryByText("Nothing to show yet")).toBeNull();
  });

  it("shows a skeleton while a tile loads", async () => {
    const Pending = () => {
      throw new Promise<void>(() => {});
    };
    dashboardTiles.push({ id: "slow", order: 1, title: "Slow tile", component: Pending });
    renderDashboard();

    expect(await screen.findByRole("heading", { level: 2, name: "Slow tile" })).toBeVisible();
    expect(screen.getByLabelText("Loading Slow tile")).toBeVisible();
  });
});
