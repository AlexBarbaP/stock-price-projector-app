import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";
import { dashboardTiles } from "@/features/dashboard/tiles";
import { MonthPlanTile, YearlyProgressTile } from "./PlanTiles";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const sale = { symbol_id: "sym-1", shares: "20", limit_price: "98.4000", amount: "1968.00" };

const currentMonth = (over: Record<string, unknown> = {}) => ({
  month: 11,
  kind: "current",
  withdrawn: "500.00",
  amount: "2000.00",
  still_to_sell: "1500.00",
  planned_proceeds: "1968.00",
  sales: [sale],
  skipped: [],
  nothing_to_sell: null,
  ...over,
});

const plan = (month: Record<string, unknown> = currentMonth(), over = {}) => ({
  status: "ok",
  year: 2026,
  portfolio_label: "overpriced",
  multiplier: "1.50",
  summary: {
    target: "24000.00",
    withdrawn_so_far: "14200.00",
    projected_year_end: "22900.00",
    shortfall: "1100.00",
    progress: "0.5917",
  },
  months: [month],
  ...over,
});

let planBody: unknown;
let planCalls = 0;

function stubApi(onSale?: (body: unknown) => Response | Promise<Response>) {
  planCalls = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const key = `${request.method} ${new URL(request.url).pathname}`;
      if (key === "GET /api/v1/auth/registration") return json({ open: false });
      if (key === "GET /api/v1/auth/session") return json({ identifier: "owner@example.com" });
      if (key === "GET /api/v1/notifications/unread-count") return json({ count: 0 });
      if (key === "GET /api/v1/system/status") return json({ status: "ok", database: "ready" });
      if (key === "GET /api/v1/withdrawal/plan") {
        planCalls += 1;
        return json(planBody);
      }
      if (key === "POST /api/v1/withdrawal/sales" && onSale) return onSale(await request.json());
      if (key === "GET /api/v1/symbols")
        return json({
          items: [{ id: "sym-1", ticker: "EXSP", name: "Example S&P 500" }],
          next_cursor: null,
        });
      throw new Error(`unexpected request ${key}`);
    }),
  );
}

beforeEach(() => {
  dashboardTiles.length = 0;
  dashboardTiles.push(
    { id: "month-plan", order: 14, title: "This month's plan", component: MonthPlanTile },
    { id: "yearly-progress", order: 12, title: "Yearly progress", component: YearlyProgressTile },
  );
});

function renderDashboard() {
  render(<App router={createAppRouter(createMemoryHistory({ initialEntries: ["/"] }))} />);
}

const ADVICE = "Estimates based on historical prices, not investment advice.";

describe("Dashboard plan tiles", () => {
  it("fills both tiles from one plan request", async () => {
    planBody = plan();
    stubApi();
    renderDashboard();

    const month = await screen.findByRole("region", { name: "This month's plan" });
    expect(await within(month).findByText("€ 2.000,00")).toBeVisible();
    expect(within(month).getByText(/Withdrawn € 500,00, still to sell € 1.500,00/)).toBeVisible();
    expect(await within(month).findByText("Example S&P 500")).toBeVisible();
    expect(within(month).getByText(/20 shares, limit € 98,40 \(≈ € 1\.968,00\)/)).toBeVisible();
    expect(within(month).getByText(ADVICE)).toBeVisible();

    const year = screen.getByRole("region", { name: "Yearly progress" });
    expect(within(year).getByText(/Withdrawn € 14\.200,00 of € 24\.000,00/)).toBeVisible();
    expect(within(year).getByText("€ 22.900,00")).toBeVisible();
    expect(within(year).getByRole("progressbar")).toHaveAttribute("value", "0.5917");
    expect(within(year).getByText(ADVICE)).toBeVisible();
    expect(planCalls).toBe(1);
    const titles = screen.getAllByRole("heading").map((h) => h.textContent);
    expect(titles.indexOf("Yearly progress")).toBeLessThan(titles.indexOf("This month's plan"));
  });

  it("says why nothing is to be sold", async () => {
    planBody = plan(currentMonth({ sales: [], amount: null, nothing_to_sell: "target-reached" }));
    stubApi();
    renderDashboard();

    expect(await screen.findByText("Nothing to sell this month")).toBeVisible();
    expect(screen.getByText("The yearly target is already reached.")).toBeVisible();
    expect(screen.queryByRole("button", { name: /Record sale/ })).toBeNull();
  });

  it("invites setting a yearly target when there is none", async () => {
    planBody = { status: "no-target", year: 2026, months: [] };
    stubApi();
    renderDashboard();

    const links = await screen.findAllByRole("link", { name: "Set your yearly target" });
    expect(links.length).toBeGreaterThan(0);
    expect(links[0]).toHaveAttribute("href", "/settings?section=withdrawal");
    expect(screen.getAllByText(ADVICE)).toHaveLength(2);
  });

  it("records a sale in one click and refreshes both tiles", async () => {
    planBody = plan();
    const sent: unknown[] = [];
    stubApi((body) => {
      sent.push(body);
      return json({ plan_pending: false }, 201);
    });
    renderDashboard();

    fireEvent.click(await screen.findByRole("button", { name: "Record sale of Example S&P 500" }));
    const sheet = await screen.findByRole("dialog");
    await within(sheet).findByRole("option", { name: "Example S&P 500" });
    expect(within(sheet).getByLabelText("Quantity")).toHaveValue("20");
    fireEvent.change(within(sheet).getByLabelText("Date"), { target: { value: "2026-11-20" } });
    fireEvent.click(within(sheet).getByRole("button", { name: "Save" }));

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(planCalls).toBe(2));
    expect(sent).toEqual([
      { symbol_id: "sym-1", trade_date: "2026-11-20", quantity: "20", price: "98.4000", fees: "0" },
    ]);
    expect(await screen.findByText("Sale recorded. Plan updated.")).toBeVisible();
  });
});
