import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const thisYear = new Date().getFullYear();

const rates = (over: Record<string, unknown> = {}) => ({
  year: 2025,
  deemed_return: "0.0500",
  rate: "0.3000",
  allowance_per_person: "1000.00",
  fiscal_partner: false,
  owners_allocation: "1",
  ...over,
});

const line = (over: Record<string, unknown> = {}) => ({
  symbol_id: "sym-1",
  name: "Example World ETF",
  ticker: "EXWD",
  shares: "10.000000",
  price: "50.0000",
  price_date: "2024-12-31",
  value: "500.00",
  ...over,
});

const estimate = (over: Record<string, unknown> = {}) => ({
  year: 2025,
  value_date: "2025-01-01",
  first_year: 2023,
  is_estimate: true,
  lines: [
    line(),
    line({
      symbol_id: "sym-2",
      name: "Example Bond ETF",
      ticker: "EXBD",
      value: "300.00",
      price: "30.0000",
      shares: "10.000000",
    }),
  ],
  value_on_1_january: "800.00",
  household_allowance: "100.00",
  base: "700.00",
  household_tax: "10.50",
  owners_share: "10.50",
  no_tax_reason: null,
  rates: rates(),
  ...over,
});

class Failure {
  constructor(
    readonly status: number,
    readonly body: unknown,
  ) {}
}

function stubApi(byYear: Record<number, unknown>) {
  const calls: string[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const path = new URL(request.url).pathname;
      const key = `${request.method} ${path}`;
      calls.push(key);
      if (key === "GET /api/v1/auth/registration") return json({ open: false });
      if (key === "GET /api/v1/auth/session") return json({ identifier: "owner@example.com" });
      if (key === "GET /api/v1/notifications/unread-count") return json({ count: 0 });
      if (key === "GET /api/v1/system/status") return json({ status: "ok", database: "ready" });
      const match = /^GET \/api\/v1\/box3\/estimates\/(\d+)$/.exec(key);
      if (match) {
        const value = await byYear[Number(match[1])];
        return value instanceof Failure ? json(value.body, value.status) : json(value);
      }
      throw new Error(`unexpected request ${key}`);
    }),
  );
  return calls;
}

function renderBox3(year = 2025) {
  const router = createAppRouter(createMemoryHistory({ initialEntries: [`/box3?year=${year}`] }));
  render(<App router={router} />);
}

describe("Box 3 estimate page", () => {
  it("shows the problem's detail when a Symbol is not quoted in EUR", async () => {
    stubApi({
      2025: new Failure(422, {
        type: "currency-not-supported",
        title: "Unprocessable Entity",
        status: 422,
        detail: "EXUS is quoted in USD; the app handles EUR only.",
      }),
    });
    renderBox3();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "EXUS is quoted in USD; the app handles EUR only.",
    );
    expect(screen.queryByText("Could not load the estimate.")).toBeNull();
  });

  it("keeps the generic message when the failure has no detail", async () => {
    stubApi({ 2025: new Failure(500, {}) });
    renderBox3();

    expect(await screen.findByRole("alert")).toHaveTextContent("Could not load the estimate.");
  });

  it("shows the holdings on 1 January, the total and the calculation, marked as an estimate", async () => {
    stubApi({ 2025: estimate() });
    renderBox3();

    expect(await screen.findByRole("heading", { name: /Box 3 estimate/ })).toBeVisible();
    const table = await screen.findByRole("table", { name: /holdings on 1 January/i });
    expect(screen.getAllByText("Estimate")).toHaveLength(2);
    expect(within(table).getByText("Last close on or before 1 Jan")).toBeVisible();
    expect(within(table).getByText("EXWD")).toBeVisible();
    expect(within(table).getByText("Example World ETF")).toBeVisible();
    expect(within(table).getByText("€ 500,00")).toBeVisible();
    expect(within(table).getAllByText("31 dec 2024")).toHaveLength(2);
    expect(within(table).getByText("€ 800,00")).toBeVisible();

    const card = screen.getByRole("region", { name: /calculation/i });
    expect(within(card).getByText("€ 700,00")).toBeVisible();
    expect(within(card).getByText("5,00%")).toBeVisible();
    expect(within(card).getByText("30,00%")).toBeVisible();
    expect(within(card).getByText("€ 10,50")).toBeVisible();
    // No partner: no household or share lines.
    expect(within(card).queryByText(/Household tax/)).toBeNull();
    expect(within(card).queryByText(/Your (estimated )?share/)).toBeNull();
    expect(screen.getByRole("link", { name: "Edit rates for 2025 in Settings" })).toHaveAttribute(
      "href",
      "/settings?section=taxation",
    );
  });

  it("shows the doubled allowance, the household tax and your share with a fiscal partner", async () => {
    stubApi({
      2025: estimate({
        household_allowance: "2000.00",
        base: "0.00",
        household_tax: "20.00",
        owners_share: "12.00",
        rates: rates({ fiscal_partner: true, owners_allocation: "0.6" }),
      }),
    });
    renderBox3();

    const card = await screen.findByRole("region", { name: /calculation/i });
    expect(within(card).getByText(/Allowance × 2/)).toBeVisible();
    expect(within(card).getByText("€ 2.000,00")).toBeVisible();
    expect(within(card).getByText("Estimated household tax")).toBeVisible();
    expect(within(card).getByText("€ 20,00")).toBeVisible();
    expect(within(card).getByText("Your estimated share (60,00%)")).toBeVisible();
    expect(within(card).getByText("€ 12,00")).toBeVisible();
  });

  it("shows the value and no tax, with a link to Settings, when the year has no rates", async () => {
    stubApi({
      2025: estimate({
        rates: null,
        no_tax_reason: "no_rates",
        household_allowance: null,
        base: null,
        household_tax: null,
        owners_share: null,
      }),
    });
    renderBox3();

    expect(await screen.findByText(/No Box 3 rates for 2025 yet/)).toBeVisible();
    expect(screen.getByRole("link", { name: /add them in Settings/ })).toHaveAttribute(
      "href",
      "/settings?section=taxation",
    );
    expect(screen.getByText("€ 500,00")).toBeVisible();
    expect(screen.queryByRole("region", { name: /calculation/i })).toBeNull();
  });

  it("marks the row, says the total is incomplete and shows no tax when a price is missing", async () => {
    stubApi({
      2025: estimate({
        lines: [
          line(),
          line({
            symbol_id: "sym-2",
            name: "Example Bond ETF",
            ticker: "EXBD",
            price: null,
            price_date: null,
            value: null,
          }),
        ],
        value_on_1_january: "500.00",
        household_allowance: null,
        base: null,
        household_tax: null,
        owners_share: null,
        no_tax_reason: "price_missing",
      }),
    });
    renderBox3();

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/total on 1 January is incomplete/i);
    expect(alert).toHaveTextContent(/no tax is shown/i);
    expect(alert).toHaveTextContent("EXBD");
    const table = await screen.findByRole("table", { name: /holdings on 1 January/i });
    expect(within(table).getByText("No price")).toBeVisible();
    expect(screen.queryByText("€ 10,50")).toBeNull();
    const card = screen.getByRole("region", { name: /calculation/i });
    expect(within(card).getByText("5,00%")).toBeVisible();
    expect(within(card).getByText("30,00%")).toBeVisible();
    expect(
      within(card).getByRole("link", { name: "Edit rates for 2025 in Settings" }),
    ).toBeVisible();
    expect(within(card).queryByText(/Estimated tax/)).toBeNull();
  });

  it("says the total is incomplete when the year has no rates and a price is missing", async () => {
    stubApi({
      2025: estimate({
        lines: [
          line({
            symbol_id: "sym-2",
            name: "Example Bond ETF",
            ticker: "EXBD",
            price: null,
            price_date: null,
            value: null,
          }),
        ],
        value_on_1_january: "0.00",
        rates: null,
        no_tax_reason: "no_rates",
        household_allowance: null,
        base: null,
        household_tax: null,
        owners_share: null,
      }),
    });
    renderBox3();

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/total on 1 January is incomplete/i);
    expect(alert).toHaveTextContent("EXBD");
    expect(screen.getByText(/No Box 3 rates for 2025 yet/)).toBeVisible();
    expect(screen.getByText(/Total on 1 January/).closest("tr")).toHaveTextContent(/incomplete/i);
  });

  it("marks the partner tax rows as estimated", async () => {
    stubApi({
      2025: estimate({
        household_tax: "20.00",
        owners_share: "12.00",
        rates: rates({ fiscal_partner: true, owners_allocation: "0.6" }),
      }),
    });
    renderBox3();

    const card = await screen.findByRole("region", { name: /calculation/i });
    expect(within(card).getByText("Estimated household tax")).toBeVisible();
    expect(within(card).getByText("Your estimated share (60,00%)")).toBeVisible();
  });

  it("offers years from the first transaction's year to now and loads the one picked", async () => {
    const calls = stubApi({
      2025: estimate(),
      2024: estimate({ year: 2024, rates: rates({ year: 2024 }), value_on_1_january: "400.00" }),
      [thisYear]: estimate({ year: thisYear, rates: rates({ year: thisYear }) }),
    });
    renderBox3();

    const picker = await screen.findByLabelText("Year");
    await screen.findByRole("table", { name: /holdings on 1 January/i });
    const options = within(picker)
      .getAllByRole("option")
      .map((o) => o.textContent);
    expect(options).toEqual(
      Array.from({ length: thisYear - 2023 + 1 }, (_, i) => String(2023 + i)),
    );

    fireEvent.change(picker, { target: { value: "2024" } });
    expect(
      await screen.findByRole("link", { name: "Edit rates for 2024 in Settings" }),
    ).toBeVisible();
    await waitFor(() => expect(calls).toContain("GET /api/v1/box3/estimates/2024"));
  });

  it("does not show the previous year's figures while a new year loads", async () => {
    let release: (value: unknown) => void = () => {};
    stubApi({
      2025: estimate(),
      2024: new Promise((resolve) => (release = resolve)),
    });
    renderBox3();
    await screen.findByRole("table", { name: /holdings on 1 January 2025/i });

    fireEvent.change(screen.getByLabelText("Year"), { target: { value: "2024" } });
    await waitFor(() => expect(screen.getByLabelText("Year")).toHaveValue("2024"));

    expect(screen.queryByRole("table", { name: /holdings on 1 January 2025/i })).toBeNull();
    release(estimate({ year: 2024, rates: rates({ year: 2024 }) }));
    expect(await screen.findByRole("table", { name: /holdings on 1 January 2024/i })).toBeVisible();
  });

  it("ignores a year beyond next year in the URL", async () => {
    const calls = stubApi({
      [thisYear]: estimate({ year: thisYear, rates: rates({ year: thisYear }) }),
    });
    renderBox3(9999);

    await waitFor(() => expect(calls.join("\n")).toContain("estimates/"));
    expect(calls.filter((c) => c.includes("9999"))).toEqual([]);
  });
});
