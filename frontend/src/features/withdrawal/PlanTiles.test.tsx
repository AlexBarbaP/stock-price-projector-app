import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";
import { showTiles } from "@/test/dashboardTiles";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const sale = { symbol_id: "sym-1", shares: "20", limit_price: "98.4000", amount: "1968.00" };

const currentMonth = (over: Record<string, unknown> = {}) => ({
  month: 11,
  kind: "current",
  withdrawn: "500.00",
  amount: "2468.00",
  still_to_sell: "1968.00",
  planned_proceeds: "1968.00",
  sales: [sale],
  skipped: [],
  nothing_to_sell: null,
  ...over,
});

const plan = (month: Record<string, unknown> = currentMonth(), over = {}) => ({
  status: "ok",
  year: 2026,
  plan_month: "2026-11",
  portfolio_label: "overpriced",
  multiplier: "1.50",
  summary: {
    target: "24000.00",
    withdrawn_so_far: "14200.00",
    projected_year_end: "22900.00",
    shortfall: "1100.00",
    progress: "0.5917",
    projected_progress: "0.9542",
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
        if (planBody === "never") return new Promise<Response>(() => {});
        return json(planBody);
      }
      if (key === "POST /api/v1/withdrawal/sales" && onSale) return onSale(await request.json());
      // The sell sheet asks for its amount and the shares held.
      if (key === "POST /api/v1/transactions/preview") return json({ amount: "1962.00" });
      if (key.startsWith("GET /api/v1/holdings/")) return json({ shares: "120.000000" });
      if (key === "GET /api/v1/symbols")
        return json({
          items: [{ id: "sym-1", ticker: "EXSP", name: "Example S&P 500", isin: "XS0000FAKE01" }],
          next_cursor: null,
        });
      throw new Error(`unexpected request ${key}`);
    }),
  );
}

beforeEach(() => showTiles("month-plan", "yearly-progress"));

function renderDashboard() {
  render(<App router={createAppRouter(createMemoryHistory({ initialEntries: ["/"] }))} />);
}

const ADVICE = "Estimates based on historical prices, not investment advice.";

describe("Dashboard plan tiles", () => {
  it("shows a Yearly progress skeleton: title, figure, bar and two lines, no content", async () => {
    planBody = "never";
    stubApi();
    renderDashboard();

    const loading = await screen.findByLabelText("Loading Yearly progress");
    expect(within(loading).getByRole("heading", { name: "Yearly progress" })).toBeVisible();
    expect(loading.querySelectorAll("[data-slot=skeleton]")).toHaveLength(4);
    expect(within(loading).queryByText(/Withdrawn/)).toBeNull();
  });

  it("shows a This month's plan skeleton: amount and two sale rows, no links", async () => {
    planBody = "never";
    stubApi();
    renderDashboard();

    const loading = await screen.findByLabelText("Loading This month's plan");
    expect(within(loading).getByRole("heading", { name: "This month's plan" })).toBeVisible();
    expect(loading.querySelectorAll("[data-slot=skeleton]").length).toBeGreaterThanOrEqual(7);
    expect(within(loading).queryByRole("link")).toBeNull();
  });

  it("fills the plan tile from one request: month, amount, the designed sale lines and the notice in its box", async () => {
    planBody = plan();
    stubApi();
    renderDashboard();

    const month = within(await screen.findByRole("region", { name: /^This month's plan/ }));
    expect(month.getByRole("heading", { name: /This month's plan\s+· nov 2026/ })).toBeVisible();
    expect(month.getByRole("link", { name: "Open withdrawal plan" })).toHaveAttribute(
      "href",
      "/withdrawal-plan",
    );
    expect(await month.findByText("≈ € 1.968,00")).toBeVisible();
    expect(month.getByText("Suggested amount")).toBeVisible();
    expect(await month.findByText("Sell 20 shares of Example S&P 500")).toBeVisible();
    expect(month.getByText("€ 98,40")).toBeVisible();
    expect(month.getByText(/· ≈ € 1\.968,00/)).toBeVisible();
    expect(month.queryByText(/still to sell/)).toBeNull();
    expect(month.getByRole("note")).toHaveTextContent(ADVICE);
    expect(planCalls).toBe(1);
  });

  it("makes the first Record sale primary with a check and the others outline", async () => {
    const second = { symbol_id: "sym-2", shares: "13", limit_price: "61.2000", amount: "795.60" };
    planBody = plan(currentMonth({ sales: [sale, second] }));
    stubApi();
    renderDashboard();

    const buttons = await screen.findAllByRole("button", { name: /^Record sale of/ });
    expect(buttons).toHaveLength(2);
    expect(buttons[0]).toHaveAttribute("data-variant", "default");
    expect(buttons[0].querySelector("svg")).not.toBeNull();
    expect(buttons[1]).toHaveAttribute("data-variant", "outline");
    expect(buttons[1].querySelector("svg")).toBeNull();
  });

  it("says share, not shares, for one share", async () => {
    planBody = plan(currentMonth({ sales: [{ ...sale, shares: "1" }] }));
    stubApi();
    renderDashboard();

    expect(await screen.findByText("Sell 1 share of Example S&P 500")).toBeVisible();
  });

  it("shows what is still to sell this month, not the month's amount, once part is withdrawn", async () => {
    planBody = plan(
      currentMonth({ withdrawn: "500.00", amount: "2468.00", still_to_sell: "1968.00" }),
    );
    stubApi();
    renderDashboard();

    const month = within(await screen.findByRole("region", { name: /^This month's plan/ }));
    const figure = await month.findByText("≈ € 1.968,00");
    expect(figure.previousElementSibling).toHaveTextContent("Suggested amount");
    expect(month.queryByText("≈ € 2.468,00")).toBeNull();
  });

  it("marks the suggested amount stale when the plan's prices are", async () => {
    planBody = plan(currentMonth(), { prices_as_of: "2026-11-20T17:35:00Z", prices_stale: true });
    stubApi();
    renderDashboard();

    const month = within(await screen.findByRole("region", { name: /^This month's plan/ }));
    expect(await month.findByText("Stale: prices from 20 nov")).toBeVisible();
  });

  it("shows no stale mark when the plan's prices are fresh", async () => {
    planBody = plan(currentMonth(), { prices_as_of: "2026-11-20T17:35:00Z", prices_stale: false });
    stubApi();
    renderDashboard();

    await screen.findByText("≈ € 1.968,00");
    expect(screen.queryByText(/^Stale: prices from/)).toBeNull();
  });

  it("fills Yearly progress: year, figures, the bar with its projected segment, percent, projection and shortfall", async () => {
    planBody = plan();
    stubApi();
    renderDashboard();

    const year = within(await screen.findByRole("region", { name: "Yearly progress" }));
    expect(await year.findByText("2026")).toBeVisible();
    expect(year.getByText("€ 14.200,00", { exact: false })).toBeVisible();
    expect(year.getByText("of € 24.000,00")).toBeVisible();
    const bar = year.getByRole("progressbar", { name: "Withdrawn this year" });
    expect(bar).toHaveAttribute("aria-valuenow", "59.17");
    expect(bar.querySelector("[data-segment=projected]")).not.toBeNull();
    expect(year.getByText("Withdrawn 59%")).toBeVisible();
    expect(year.getByText("€ 22.900,00")).toBeVisible();
    expect(
      year.getByText("€ 1.100,00 below target by year-end. The target is soft; no catch-up."),
    ).toBeVisible();
    expect(year.queryByRole("note")).toBeNull();
  });

  it("says there is no shortfall when the API's shortfall is zero", async () => {
    planBody = plan();
    (planBody as { summary: { shortfall: string } }).summary.shortfall = "0.00";
    stubApi();
    renderDashboard();

    expect(
      await screen.findByText("No shortfall: the projection reaches the target by year-end."),
    ).toBeVisible();
  });

  it("says why nothing is to be sold", async () => {
    planBody = plan(currentMonth({ sales: [], amount: null, nothing_to_sell: "target-reached" }));
    stubApi();
    renderDashboard();

    expect(await screen.findByText("Nothing to sell this month")).toBeVisible();
    expect(screen.getByText("The yearly target is already reached.")).toBeVisible();
    expect(screen.queryByRole("button", { name: /Record sale/ })).toBeNull();
  });

  it("invites setting a yearly target when there is none, without the advice notice", async () => {
    planBody = { status: "no-target", year: 2026, months: [] };
    stubApi();
    renderDashboard();

    const year = within(await screen.findByRole("region", { name: "Yearly progress" }));
    expect(await year.findByText("No yearly target set")).toBeVisible();
    expect(
      year.getByText("The plan needs a yearly target to suggest monthly sales."),
    ).toBeVisible();
    expect(year.getByRole("link", { name: "Set your yearly target" })).toHaveAttribute(
      "href",
      "/settings?section=withdrawal",
    );
    const month = within(screen.getByRole("region", { name: "This month's plan" }));
    expect(
      month.getByText("A plan appears once you hold ETFs and have set a yearly target."),
    ).toBeVisible();
    expect(screen.queryByRole("note")).toBeNull();
  });

  it("says there is no plan for a month the plan lacks", async () => {
    planBody = plan(currentMonth({ kind: "past" }));
    stubApi();
    renderDashboard();

    expect(await screen.findByText("No plan for this month.")).toBeVisible();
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
    await waitFor(() =>
      expect(within(sheet).getByRole("combobox", { name: "Symbol" })).toHaveTextContent(
        "Example S&P 500",
      ),
    );
    expect(within(sheet).getByLabelText("Shares")).toHaveValue("20");
    fireEvent.change(within(sheet).getByLabelText("Date"), { target: { value: "2026-11-20" } });
    fireEvent.click(within(sheet).getByRole("button", { name: "Record sale" }));

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    await waitFor(() => expect(planCalls).toBe(2));
    expect(sent).toEqual([
      {
        symbol_id: "sym-1",
        trade_date: "2026-11-20",
        quantity: "20",
        price: "98.40",
        fees: "0.00",
      },
    ]);
    // The same toast as on the Plan page, not a status line in the tile.
    const title = await screen.findByText("Sale recorded. Plan updated.");
    const toast = title.closest("[data-sonner-toast]") as HTMLElement;
    expect(toast).not.toBeNull();
    expect(within(toast).getByRole("link", { name: "View in wallet" })).toHaveAttribute(
      "href",
      "/wallet",
    );
    expect(within(toast).getByText(/20 × Example S&P 500 added to your wallet/)).toBeVisible();
    expect(
      within(screen.getByRole("region", { name: /^This month's plan/ })).queryByRole("status"),
    ).toBeNull();
  });
});
