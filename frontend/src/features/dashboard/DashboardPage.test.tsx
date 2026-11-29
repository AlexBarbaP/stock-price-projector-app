import { createMemoryHistory } from "@tanstack/react-router";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { useSuspenseQuery } from "@tanstack/react-query";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";
import { showTiles } from "@/test/dashboardTiles";
import { DashboardCard } from "./DashboardCard";
import { dashboardTiles } from "./tiles";

const json = (body: unknown) =>
  new Response(JSON.stringify(body), { headers: { "content-type": "application/json" } });

const holdings = (rows: unknown[], prices_as_of: string | null = "2026-11-20T17:35:00Z") => ({
  rows,
  totals: {
    cost_basis: "5200.00",
    current_value: "6100.00",
    unrealized_gain: "900.00",
    unrealized_gain_pct: "17.31",
    realized_gain: "0.00",
    dividends: "0.00",
    fees_paid: "0.00",
  },
  prices_as_of,
  data_age_seconds: 60,
  incomplete: false,
  held_count: rows.length,
});
const heldRow = { symbol_id: "sym-1", shares: "40.000000" };
const noPlan = { status: "no-target", year: 2026, months: [] };

/** Answers every request the five real tiles make; `over` replaces one answer by "METHOD /path". */
function renderDashboard(over: Record<string, () => unknown> = {}) {
  const answers: Record<string, () => unknown> = {
    "GET /api/v1/auth/registration": () => ({ open: false }),
    "GET /api/v1/auth/session": () => ({ identifier: "owner@example.com" }),
    "GET /api/v1/holdings": () => holdings([heldRow]),
    "POST /api/v1/symbols/quotes/refresh": () => [],
    "GET /api/v1/withdrawal/plan": () => noPlan,
    "GET /api/v1/valuation/labels": () => ({ items: [], next_cursor: null }),
    "GET /api/v1/notifications/unread-count": () => ({ count: 0 }),
    "GET /api/v1/notifications": () => ({ items: [], next_cursor: null }),
    "GET /api/v1/symbols": () => ({ items: [], next_cursor: null }),
    ...over,
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const key = `${request.method} ${new URL(request.url).pathname}`;
      const answer = answers[key];
      return json(answer ? answer() : { status: "ok", database: "ready" });
    }),
  );
  const router = createAppRouter(createMemoryHistory({ initialEntries: ["/"] }));
  render(<App router={router} />);
  return router;
}

const slow = () => {
  throw new Promise<void>(() => {});
};
const skeleton = () => <p>skeleton</p>;

describe("Dashboard", () => {
  beforeEach(() =>
    showTiles(
      "portfolio-value",
      "yearly-progress",
      "unread-notifications",
      "month-plan",
      "valuation-labels",
    ),
  );

  it("has the designed header: title, meta line and a Search symbols button", async () => {
    renderDashboard();

    expect(await screen.findByRole("heading", { level: 1, name: "Dashboard" })).toBeVisible();
    expect(screen.getByText("What to do this month, at a glance.")).toBeVisible();
    const main = within(screen.getByRole("main"));
    expect(main.getByRole("link", { name: "Search symbols" })).toHaveAttribute("href", "/symbols");
  });

  it("lays out the five tiles in the designed order and spans, with no Symbols tile and no system status", async () => {
    renderDashboard();

    await screen.findByText("1 ETF");
    await screen.findByText("No notifications");
    await screen.findByText("No yearly target set");
    await screen.findByText("Each ETF you hold gets a label: overpriced, on price or underpriced.");
    const titles = screen.getAllByRole("heading", { level: 2 });
    expect(titles.map((heading) => heading.textContent)).toEqual([
      "Portfolio value",
      "Yearly progress",
      "Unread notifications",
      "This month's plan",
      "Valuation labels",
    ]);
    const spanOf = (el: HTMLElement | null): string | undefined =>
      el === null
        ? undefined
        : (/col-span-(\d+)/.exec(el.className)?.[1] ?? spanOf(el.parentElement));
    const spans = titles.map(spanOf);
    expect(spans).toEqual(["4", "4", "4", "7", "5"]);
    expect(screen.getByRole("main").querySelector(".grid")).toHaveClass("grid-cols-12", "gap-4");
    expect(screen.queryByText("Symbols")).toBeNull();
    expect(screen.queryByText(/System status|Backend ready|Checking backend/)).toBeNull();
  });

  it("shows the first-run card with Import and Add buttons when there are no transactions, tiles below it", async () => {
    renderDashboard({ "GET /api/v1/holdings": () => holdings([]) });

    const heading = await screen.findByRole("heading", { name: "No transactions yet" });
    const card = within(heading.closest("section") as HTMLElement);
    expect(card.getByRole("link", { name: "Import from DEGIRO or IBKR" })).toHaveAttribute(
      "href",
      "/import",
    );
    expect(card.getByRole("link", { name: "Add a transaction" })).toHaveAttribute(
      "href",
      "/wallet",
    );
    expect(
      card.getByText(
        /Import your history from DEGIRO or Interactive Brokers, or add a transaction by hand/,
      ),
    ).toBeVisible();
    expect(screen.getByRole("heading", { name: "Portfolio value" })).toBeVisible();
  });

  it("shows no first-run card once there are holdings, even when every other tile is empty", async () => {
    renderDashboard();

    await waitFor(() => expect(screen.getByText("1 ETF")).toBeVisible());
    expect(screen.queryByRole("heading", { name: "No transactions yet" })).toBeNull();
  });

  it("shows the first-run card for a wallet with no transactions even when a notification is unread", async () => {
    renderDashboard({
      "GET /api/v1/holdings": () => holdings([]),
      "GET /api/v1/notifications/unread-count": () => ({ count: 1 }),
    });

    expect(await screen.findByRole("heading", { name: "No transactions yet" })).toBeVisible();
  });

  it("warns that market data is unavailable, with the price date, and prefixes the labels footnote, when the refresh says stale", async () => {
    renderDashboard({
      "POST /api/v1/symbols/quotes/refresh": () => [
        { symbol_id: "sym-1", latest_price: null, stale: true },
      ],
      "GET /api/v1/valuation/labels": () => ({
        items: [
          {
            symbol_id: "sym-1",
            name: "Example ETF",
            label: "overpriced",
            score: 47,
            period: "1Y",
            last_price_date: "2026-11-18",
          },
          {
            symbol_id: "sym-2",
            name: "Other ETF",
            label: "underpriced",
            score: 12,
            period: "1Y",
            last_price_date: "2026-11-20",
          },
        ],
        next_cursor: null,
        // The board behind the page has an older close than the two entries shown.
        oldest_last_price_date: "2026-11-17",
        shared_period: "1Y",
      }),
    });

    const alert = await screen.findByText("Market data unavailable");
    expect(alert.closest("[data-slot=alert]")).toHaveTextContent(
      "Values and labels use prices from 20 nov, 18:35. They update when the provider is back.",
    );
    expect(
      await screen.findByText(
        "Based on closes up to 17 nov. For a 1-month sell window (1Y analysis period).",
      ),
    ).toBeVisible();
  });

  const staleRefresh = () => [{ symbol_id: "sym-1", latest_price: null, stale: true }];
  const planWith = (prices_stale: boolean) => ({
    status: "ok",
    year: 2026,
    plan_month: "2026-11",
    prices_as_of: "2026-11-20T17:35:00Z",
    prices_stale,
    months: [],
  });

  it("names the plan in the warning only when the plan's own prices are stale", async () => {
    renderDashboard({
      "POST /api/v1/symbols/quotes/refresh": staleRefresh,
      "GET /api/v1/withdrawal/plan": () => planWith(true),
    });

    const alert = await screen.findByText("Market data unavailable");
    await waitFor(() =>
      expect(alert.closest("[data-slot=alert]")).toHaveTextContent(
        "Values, labels and this month's plan use prices from 20 nov, 18:35.",
      ),
    );
  });

  it("does not say the plan uses old prices when the plan's prices are fresh", async () => {
    renderDashboard({
      "POST /api/v1/symbols/quotes/refresh": staleRefresh,
      "GET /api/v1/withdrawal/plan": () => planWith(false),
    });

    const alert = await screen.findByText("Market data unavailable");
    await screen.findByText("1 ETF");
    expect(alert.closest("[data-slot=alert]")).not.toHaveTextContent(/plan/);
  });

  it("clears the grid's busy mark once every tile has loaded", async () => {
    renderDashboard();

    await screen.findByText("No notifications");
    await screen.findByText("1 ETF");
    await screen.findByText("No yearly target set");
    await screen.findByText("Each ETF you hold gets a label: overpriced, on price or underpriced.");
    await waitFor(() =>
      expect(screen.getByRole("main").querySelector(".grid")).not.toHaveAttribute("aria-busy"),
    );
  });

  it("shows no warning when the prices are fresh", async () => {
    renderDashboard();

    await waitFor(() => expect(screen.getByText("1 ETF")).toBeVisible());
    expect(screen.queryByText("Market data unavailable")).toBeNull();
  });

  it("refreshes the quotes once for the whole page", async () => {
    renderDashboard();
    await waitFor(() => expect(screen.getByText("1 ETF")).toBeVisible());

    const refreshes = vi.mocked(fetch).mock.calls.filter(([input, init]) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      return request.method === "POST" && request.url.endsWith("/symbols/quotes/refresh");
    });
    expect(refreshes).toHaveLength(1);
  });
});

describe("Dashboard tiles that load or fail", () => {
  beforeEach(() => {
    dashboardTiles.length = 0;
  });

  it("shows the tile's skeleton while it loads", async () => {
    dashboardTiles.push({
      id: "slow",
      order: 1,
      span: 4,
      title: "Slow tile",
      component: slow,
      skeleton,
    });
    renderDashboard();

    expect(await screen.findByText("skeleton")).toBeVisible();
  });

  it("marks the grid busy while a tile loads, not the tile", async () => {
    dashboardTiles.length = 0;
    dashboardTiles.push({
      id: "slow",
      order: 1,
      span: 4,
      title: "Slow tile",
      component: slow,
      skeleton: () => <DashboardCard title="Slow tile" loading />,
    });
    renderDashboard();

    const loading = await screen.findByLabelText("Loading Slow tile");
    expect(loading).not.toHaveAttribute("aria-busy");
    expect(screen.getByRole("main").querySelector(".grid")).toHaveAttribute("aria-busy", "true");
  });

  it("shows a small error card for a failing tile and still renders the others", async () => {
    vi.spyOn(console, "error").mockImplementation(() => {});
    const Broken = () => {
      throw new Error("boom");
    };
    dashboardTiles.push(
      { id: "a", order: 1, span: 4, title: "Broken tile", component: Broken, skeleton },
      {
        id: "b",
        order: 2,
        span: 4,
        title: "Fine tile",
        component: () => <p>fine body</p>,
        skeleton,
      },
    );
    renderDashboard();

    expect(await screen.findByRole("alert")).toHaveTextContent("Broken tile could not be loaded.");
    expect(screen.getByText("fine body")).toBeVisible();
    expect(screen.getByRole("heading", { level: 1, name: "Dashboard" })).toBeVisible();
  });

  describe("a tile whose query fails", () => {
    function flakyTile(load: () => Promise<string>) {
      dashboardTiles.push({
        id: "flaky",
        order: 1,
        span: 4,
        title: "Flaky tile",
        skeleton,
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
