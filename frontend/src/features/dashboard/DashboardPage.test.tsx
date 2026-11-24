import { createMemoryHistory } from "@tanstack/react-router";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { useSuspenseQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";
import { dashboardTiles, type DashboardTile } from "./tiles";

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
  return router;
}

const reporting =
  (hasData: boolean, text: string): DashboardTile["component"] =>
  ({ onHasData }) => {
    useEffect(() => onHasData(hasData), [onHasData]);
    return <p>{text}</p>;
  };

beforeEach(() => {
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

  it("hides the empty state once any tile reports data", async () => {
    dashboardTiles.push(
      { id: "a", order: 1, title: "Empty tile", component: reporting(false, "nothing") },
      { id: "b", order: 2, title: "Full tile", component: reporting(true, "something") },
    );
    renderDashboard();

    expect(await screen.findByText("something")).toBeVisible();
    await waitFor(() => expect(screen.queryByText("Nothing to show yet")).toBeNull());
  });

  it("keeps the empty state while every tile reports no data", async () => {
    dashboardTiles.push({
      id: "a",
      order: 1,
      title: "Empty tile",
      component: reporting(false, "nothing"),
    });
    renderDashboard();

    expect(await screen.findByText("nothing")).toBeVisible();
    expect(screen.getByText("Nothing to show yet")).toBeVisible();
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

  it("shows a small error card for a failing tile and still renders the others", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    const Broken = () => {
      throw new Error("boom");
    };
    dashboardTiles.push(
      { id: "a", order: 1, title: "Broken tile", component: Broken },
      { id: "b", order: 2, title: "Fine tile", component: () => <p>fine body</p> },
    );
    renderDashboard();

    expect(await screen.findByRole("alert")).toHaveTextContent("Broken tile");
    expect(screen.getByText("fine body")).toBeVisible();
    expect(screen.getByRole("heading", { level: 1, name: "Dashboard" })).toBeVisible();
  });

  it("keeps the first-run state hidden when a tile fails before it reports (ADR 0021)", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    const Broken = () => {
      throw new Error("boom");
    };
    dashboardTiles.push(
      { id: "a", order: 1, title: "Empty tile", component: reporting(false, "nothing") },
      { id: "b", order: 2, title: "Broken tile", component: Broken },
    );
    renderDashboard();

    expect(await screen.findByRole("alert")).toHaveTextContent("Broken tile");
    expect(screen.getByText("nothing")).toBeVisible();
    expect(screen.queryByText("Nothing to show yet")).toBeNull();
  });

  describe("a tile whose query fails", () => {
    function flakyTile(load: () => Promise<string>) {
      dashboardTiles.push({
        id: "flaky",
        order: 1,
        title: "Flaky tile",
        component: function Flaky() {
          const { data } = useSuspenseQuery({ queryKey: ["flaky-tile"], queryFn: load });
          return <p>{data}</p>;
        },
      });
    }

    it("recovers through the Retry button", async () => {
      vi.spyOn(console, "error").mockImplementation(() => {});
      const load = vi
        .fn<() => Promise<string>>()
        .mockRejectedValueOnce(new Error("blip"))
        .mockResolvedValue("tile data");
      flakyTile(load);
      renderDashboard();

      expect(await screen.findByRole("alert")).toHaveTextContent("Flaky tile");
      fireEvent.click(screen.getByRole("button", { name: "Retry" }));

      expect(await screen.findByText("tile data")).toBeVisible();
      expect(screen.queryByRole("alert")).toBeNull();
      expect(load).toHaveBeenCalledTimes(2);
    });

    it("refetches when the Dashboard is left and revisited", async () => {
      vi.spyOn(console, "error").mockImplementation(() => {});
      const load = vi
        .fn<() => Promise<string>>()
        .mockRejectedValueOnce(new Error("blip"))
        .mockResolvedValue("tile data");
      flakyTile(load);
      const router = renderDashboard();
      expect(await screen.findByRole("alert")).toHaveTextContent("Flaky tile");

      await act(() => router.navigate({ to: "/settings" }));
      await screen.findByRole("heading", { level: 1, name: "Settings" });
      await act(() => router.navigate({ to: "/" }));

      expect(await screen.findByText("tile data")).toBeVisible();
      expect(load).toHaveBeenCalledTimes(2);
    });
  });
});
