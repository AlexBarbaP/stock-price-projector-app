import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import { LongevityPanel } from "./LongevityPanel";

vi.mock("./LongevityChart", () => ({
  default: ({
    data,
    shown,
  }: {
    data: { percentiles: unknown[] };
    shown: Record<string, boolean>;
  }) => (
    <div
      data-testid="longevity-chart"
      data-points={data.percentiles.length}
      data-shown={Object.entries(shown)
        .filter(([, on]) => on)
        .map(([name]) => name)
        .join(",")}
    />
  ),
}));

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const lifetime = (years: string, until: number | null, over: Record<string, unknown> = {}) => ({
  years,
  months: Math.round(Number(years) * 12),
  beyond_horizon: false,
  until_year: until,
  ...over,
});

const longevity = (over: Record<string, unknown> = {}) => ({
  status: "ok",
  target: "24000.00",
  what_if: false,
  median: lifetime("19.3", 2045),
  pessimistic: lifetime("13.1", 2039),
  paths: 10000,
  pessimistic_percentile: 10,
  horizon_months: 600,
  history_start: "2006-03-14",
  last_price_date: "2026-11-25",
  drift_annual: "0.0612",
  volatility_annual: "0.1534",
  holdings_value: "182410.37",
  monthly_withdrawal: "2000.00",
  seeded: true,
  inflation_adjusted: false,
  percentiles: [
    { year: 2026, p10: "182410.37", p50: "182410.37", p90: "182410.37" },
    { year: 2027, p10: "150000.00", p50: "170500.50", p90: "230000.00" },
  ],
  ...over,
});

const emptyLongevity = (status: string) =>
  longevity({
    status,
    target: null,
    median: null,
    pessimistic: null,
    history_start: null,
    last_price_date: null,
    drift_annual: null,
    volatility_annual: null,
    holdings_value: null,
    monthly_withdrawal: null,
    percentiles: [],
  });

let targets: (string | null)[] = [];

function stub(answer: (target: string | null) => unknown | Response) {
  targets = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const url = new URL(request.url);
      if (url.pathname === "/api/v1/auth/registration") return json({ open: false });
      if (url.pathname === "/api/v1/auth/session") return json({ identifier: "owner@example.com" });
      if (url.pathname === "/api/v1/withdrawal/longevity") {
        const target = url.searchParams.get("target");
        targets.push(target);
        const body = answer(target);
        return body instanceof Response ? body : json(body);
      }
      throw new Error(`unexpected ${url.pathname}`);
    }),
  );
}

async function renderPanel() {
  const root = createRootRoute({ component: LongevityPanel });
  const router = createRouter({
    routeTree: root,
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  return screen.findByRole("region", { name: "Longevity" });
}

const flat = (el: HTMLElement) => (el.textContent ?? "").replaceAll(" ", " ");

describe("LongevityPanel", () => {
  it("has an h3 title with the Chart and Show as table segments", async () => {
    stub(() => longevity());
    const panel = await renderPanel();

    expect(within(panel).getByRole("heading", { level: 3, name: "Longevity" })).toBeVisible();
    expect(within(panel).getByRole("radio", { name: "Chart" })).toHaveAttribute(
      "aria-checked",
      "true",
    );
    expect(within(panel).getByRole("radio", { name: "Show as table" })).toBeVisible();
  });

  it("says how long the portfolio lasts in whole years, in bold", async () => {
    stub(() => longevity());
    const panel = await renderPanel();

    const result = await within(panel).findByTestId("longevity-result");
    expect(flat(result)).toBe(
      "At € 24.000,00 a year, the portfolio is projected to last about 19 years (median), 13 years (pessimistic, 10th percentile).",
    );
    expect(within(result).getByText("19 years").tagName).toBe("B");
    expect(within(result).getByText("13 years").tagName).toBe("B");
  });

  it("shows the median and pessimistic boxes with the year each runs out", async () => {
    stub(() => longevity());
    const panel = await renderPanel();

    const median = (await within(panel).findByText("Median", { selector: "h3" })).closest(
      '[data-slot="kpi-tile"]',
    ) as HTMLElement;
    expect(flat(median)).toBe("Median19 yearsuntil about 2045");
    const pessimistic = within(panel)
      .getByText("Pessimistic (10th percentile)", { selector: "h3" })
      .closest('[data-slot="kpi-tile"]') as HTMLElement;
    expect(flat(pessimistic)).toBe("Pessimistic (10th percentile)13 yearsuntil about 2039");
  });

  it("shows 50+ years and no end year for a result beyond the horizon", async () => {
    stub(() =>
      longevity({
        median: lifetime("50.0", null, { beyond_horizon: true }),
        pessimistic: lifetime("42.5", 2069),
      }),
    );
    const panel = await renderPanel();

    const result = await within(panel).findByTestId("longevity-result");
    expect(flat(result)).toBe(
      "At € 24.000,00 a year, the portfolio is projected to last about 50+ years (median), 42 years (pessimistic, 10th percentile).",
    );
    const median = within(panel)
      .getByText("Median", { selector: "h3" })
      .closest('[data-slot="kpi-tile"]') as HTMLElement;
    expect(flat(median)).toBe("Median50+ years");
  });

  it("draws the fan chart from the API's percentiles with both legend chips pressed", async () => {
    stub(() => longevity());
    const panel = await renderPanel();

    const chart = await within(panel).findByTestId("longevity-chart");
    expect(chart).toHaveAttribute("data-points", "2");
    expect(chart).toHaveAttribute("data-shown", "median,band");
    expect(within(panel).getByRole("button", { name: "Median" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(within(panel).getByRole("button", { name: "10th–90th percentile" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });

  it("sits at five of twelve columns and draws the band chip as a filled box", async () => {
    stub(() => longevity());
    const panel = await renderPanel();
    await within(panel).findByTestId("longevity-chart");
    expect(panel).toHaveClass("lg:col-span-5");
    const swatch = (name: string) =>
      within(panel).getByRole("button", { name }).querySelector("span[aria-hidden]")!;
    expect(swatch("10th–90th percentile")).toHaveClass("h-3", "border");
    expect(swatch("Median")).toHaveClass("h-0.5");
  });

  it("turns a series off with its legend chip", async () => {
    stub(() => longevity());
    const panel = await renderPanel();

    const chip = await within(panel).findByRole("button", { name: "10th–90th percentile" });
    fireEvent.click(chip);

    expect(chip).toHaveAttribute("aria-pressed", "false");
    expect(within(panel).getByTestId("longevity-chart")).toHaveAttribute("data-shown", "median");
  });

  it("shows the percentiles as a table instead of the chart", async () => {
    stub(() => longevity());
    const panel = await renderPanel();

    await within(panel).findByTestId("longevity-chart");
    fireEvent.click(within(panel).getByRole("radio", { name: "Show as table" }));

    expect(within(panel).queryByTestId("longevity-chart")).toBeNull();
    const table = within(panel).getByRole("table", { name: "Projected portfolio value" });
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((h) => flat(h)),
    ).toEqual(["Year", "10th percentile", "Median", "90th percentile"]);
    const row = within(table).getByText("2027").closest("tr") as HTMLElement;
    expect(flat(row)).toBe("2027€ 150.000,00€ 170.500,50€ 230.000,00");
  });

  it("asks for a target through a field with a € prefix, prefilled with the saved target", async () => {
    stub(() => longevity());
    const panel = await renderPanel();

    const field = await within(panel).findByLabelText("Try another yearly target");
    await waitFor(() => expect(field).toHaveValue("24.000,00"));
    expect(field).toHaveAccessibleDescription(
      expect.stringContaining("Doesn't change your plan or settings."),
    );
    expect(within(panel).getByText("€")).toBeVisible();
    expect(within(panel).getByRole("button", { name: "Project" })).toBeVisible();
  });

  it("tries a what-if target through the query only, and clears it again", async () => {
    stub((target) =>
      target === null
        ? longevity()
        : longevity({
            target: "30000.00",
            what_if: true,
            median: lifetime("22.0", 2048),
            pessimistic: lifetime("15.5", 2042),
          }),
    );
    const panel = await renderPanel();

    await within(panel).findByTestId("longevity-result");
    const field = within(panel).getByLabelText("Try another yearly target");
    fireEvent.change(field, { target: { value: "30000" } });
    fireEvent.click(within(panel).getByRole("button", { name: "Project" }));

    await waitFor(() =>
      expect(flat(within(panel).getByTestId("longevity-result"))).toContain(
        "At € 30.000,00 a year, the portfolio is projected to last about 22 years (median), 15 years",
      ),
    );
    expect(targets).toEqual([null, "30000"]);
    expect(within(panel).getByText("What-if, not saved.")).toBeVisible();
    expect(
      vi.mocked(fetch).mock.calls.filter(([r]) => r instanceof Request && r.method !== "GET"),
    ).toEqual([]);

    fireEvent.click(within(panel).getByRole("button", { name: "Use saved target" }));
    await waitFor(() =>
      expect(flat(within(panel).getByTestId("longevity-result"))).toContain("€ 24.000,00"),
    );
    expect(within(panel).queryByText("What-if, not saved.")).toBeNull();
    expect(within(panel).getByLabelText("Try another yearly target")).toHaveValue("24.000,00");
  });

  it.each([
    ["30.000", "30000"],
    ["1.234,56", "1234.56"],
    ["12,5", "12.5"],
  ])("reads %s as %s the Dutch way", async (typed, expected) => {
    stub(() => longevity());
    const panel = await renderPanel();

    await within(panel).findByTestId("longevity-result");
    fireEvent.change(within(panel).getByLabelText("Try another yearly target"), {
      target: { value: typed },
    });
    fireEvent.click(within(panel).getByRole("button", { name: "Project" }));
    await waitFor(() => expect(targets).toEqual([null, expected]));
  });

  it("refuses text without asking the API and links the message to the field", async () => {
    stub(() => longevity());
    const panel = await renderPanel();

    await within(panel).findByTestId("longevity-result");
    const field = within(panel).getByLabelText("Try another yearly target");
    expect(field).not.toHaveAttribute("aria-invalid", "true");
    fireEvent.change(field, { target: { value: "abc" } });
    fireEvent.click(within(panel).getByRole("button", { name: "Project" }));

    await waitFor(() => expect(field).toHaveAttribute("aria-invalid", "true"));
    expect(field).toHaveAccessibleDescription(
      expect.stringContaining("Enter a valid amount, for example 30000 or 30000,50."),
    );
    expect(targets).toEqual([null]);
  });

  it("states the assumptions with years only, a bold label and no drift or volatility", async () => {
    stub(() => longevity());
    const panel = await renderPanel();

    const line = await within(panel).findByTestId("longevity-assumptions");
    expect(flat(line)).toBe(
      "Assumptions: 10.000 simulated paths over the Max period (combined portfolio value, 2006–2026), seeded · € 2.000,00 withdrawn monthly · current holdings € 182.410,37 · 50-year horizon · no inflation adjustment.",
    );
    expect(within(line).getByText("Assumptions:").tagName).toBe("B");
    expect(flat(panel)).not.toMatch(/drift|volatility/i);
  });

  it("leaves out the assumptions the API does not give", async () => {
    stub(() =>
      longevity({
        seeded: false,
        holdings_value: null,
        monthly_withdrawal: null,
        inflation_adjusted: true,
      }),
    );
    const panel = await renderPanel();

    const line = await within(panel).findByTestId("longevity-assumptions");
    expect(flat(line)).toBe(
      "Assumptions: 10.000 simulated paths over the Max period (combined portfolio value, 2006–2026) · 50-year horizon · adjusted for inflation.",
    );
  });

  it("rounds a horizon that is not whole years down, never printing 50.5+", async () => {
    stub(() =>
      longevity({
        horizon_months: 606,
        median: lifetime("50.5", null, { beyond_horizon: true }),
      }),
    );
    const panel = await renderPanel();

    const result = await within(panel).findByTestId("longevity-result");
    expect(flat(result)).toContain("about 50+ years (median)");
    expect(flat(within(panel).getByTestId("longevity-assumptions"))).toContain("50-year horizon");
  });

  it("shows no assumptions when nothing is held", async () => {
    stub(() =>
      longevity({
        median: lifetime("0.0", 2026),
        pessimistic: lifetime("0.0", 2026),
        history_start: null,
        last_price_date: null,
        percentiles: [],
      }),
    );
    const panel = await renderPanel();

    const result = await within(panel).findByTestId("longevity-result");
    expect(flat(result)).toContain("last about 0 years (median), 0 years (pessimistic");
    expect(within(panel).queryByTestId("longevity-assumptions")).toBeNull();
    expect(within(panel).queryByTestId("longevity-chart")).toBeNull();
  });

  it("asks for a target when none is set, keeping the advice notice", async () => {
    stub(() => emptyLongevity("no-target"));
    const panel = await renderPanel();

    expect(await within(panel).findByRole("link", { name: "Set a yearly target" })).toBeVisible();
    expect(flat(panel)).toContain("Set a yearly target to see how long the portfolio lasts.");
    expect(within(panel).queryByTestId("longevity-result")).toBeNull();
    expect(within(panel).getByText(/not investment advice/i)).toBeVisible();
  });

  it("says when there is not enough price history", async () => {
    stub(() => emptyLongevity("no-history"));
    const panel = await renderPanel();

    expect(await within(panel).findByText(/not enough price history/i)).toBeVisible();
    expect(within(panel).queryByTestId("longevity-result")).toBeNull();
  });

  it("shows a loading skeleton, then says it could not load", async () => {
    stub(() => json({ title: "boom" }, 500));
    const panel = await renderPanel();

    expect(within(panel).getByRole("status", { name: "Loading longevity" })).toBeVisible();
    expect(await within(panel).findByRole("alert")).toHaveTextContent(
      "Could not load the longevity projection.",
    );
  });

  it("shows the API's problem detail when the projection cannot load", async () => {
    stub(() => json({ title: "Bad", detail: "Price history is being refreshed." }, 503));
    const panel = await renderPanel();

    expect(await within(panel).findByRole("alert")).toHaveTextContent(
      "Price history is being refreshed.",
    );
  });

  it("stops the table at the year the median runs out, with that row marked", async () => {
    const zero = { p10: "0.00", p50: "0.00", p90: "0.00" };
    stub(() =>
      longevity({
        median_zero_year: 2029,
        percentiles: [
          { year: 2027, p10: "150000.00", p50: "170500.50", p90: "230000.00" },
          { year: 2028, p10: "10.00", p50: "5000.00", p90: "230000.00" },
          { year: 2029, p10: "0.00", p50: "0.00", p90: "100.00" },
          { year: 2030, ...zero },
          { year: 2031, ...zero },
        ],
      }),
    );
    const panel = await renderPanel();

    await within(panel).findByTestId("longevity-chart");
    fireEvent.click(within(panel).getByRole("radio", { name: "Show as table" }));

    const table = within(panel).getByRole("table", { name: "Projected portfolio value" });
    const years = within(table)
      .getAllByRole("row")
      .slice(1)
      .map((r) => flat(r).slice(0, 4));
    expect(years).toEqual(["2027", "2028", "2029"]);
    const last = within(table).getByText("2029").closest("tr") as HTMLElement;
    expect(flat(last)).toContain("runs out");
    expect(flat(within(table).getByText("2028").closest("tr") as HTMLElement)).not.toContain(
      "runs out",
    );
  });

  it("lists every year when the median never reaches zero", async () => {
    stub(() => longevity({ median_zero_year: null }));
    const panel = await renderPanel();

    await within(panel).findByTestId("longevity-chart");
    fireEvent.click(within(panel).getByRole("radio", { name: "Show as table" }));

    const table = within(panel).getByRole("table", { name: "Projected portfolio value" });
    expect(within(table).getAllByRole("row")).toHaveLength(3);
    expect(flat(table)).not.toContain("runs out");
  });

  it("has no per-year snapshot section", async () => {
    stub(() => longevity());
    const panel = await renderPanel();

    await within(panel).findByTestId("longevity-result");
    expect(flat(panel)).not.toMatch(/saved target|snapshots/i);
  });
});
