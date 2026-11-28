import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import { ValuationSection } from "./ValuationSection";

vi.mock("./ProjectionChart", () => ({
  default: ({ hidden, bands }: { hidden: string[]; bands: { model: string | null }[] }) => (
    <div data-testid="chart">
      hidden:{hidden.join(",")} bands:{bands.length}
    </div>
  ),
}));

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const accuracy = (hit: string) => ({
  status: "measured",
  hit_rate: hit,
  median_error: "-0.0280",
  median_abs_error: "0.0415",
  samples: 42,
  reason: null,
});

const targets = { low: "92.1000", fair: "98.5000", high: "104.8000" };
const models = [
  { model: "trend_channel", model_name: "Log-linear trend channel", score: 47, targets },
  {
    model: "monte_carlo",
    model_name: "Monte Carlo (GBM)",
    score: null,
    targets,
    touch_probability: "0.38",
  },
  { model: "record_high", model_name: "Record high / drawdown", score: 12, targets },
  {
    model: "technical",
    model_name: "Technical indicators",
    score: null,
    targets: null,
    no_value_reason: "No targets for windows over 3 months",
  },
].map((m) => ({
  touch_probability: null,
  no_value_reason: null,
  warnings: [],
  accuracy: accuracy("0.6667"),
  ...m,
}));

const projection = (over: Record<string, unknown> = {}) => ({
  symbol_id: "a",
  last_price_date: "2026-11-20",
  window_end: "2027-02-22",
  window: { amount: 3, unit: "months" },
  period: { start: "2023-11-20", end: "2026-11-20" },
  period_preset: "3Y",
  suggested_period: "3Y",
  data_age_seconds: 7200,
  history: [{ date: "2026-11-20", close: "98.3100" }],
  bands: [
    {
      model: null,
      start_date: "2026-11-20",
      end_date: "2027-02-22",
      start_price: "98.3100",
      ...targets,
    },
    {
      model: "trend_channel",
      start_date: "2026-11-20",
      end_date: "2027-02-22",
      start_price: "98.3100",
      ...targets,
    },
  ],
  models,
  consensus: { models_used: ["trend_channel", "monte_carlo", "record_high"], score: 30, targets },
  target_source: {
    default_model: null,
    label: "overpriced",
    score: 47,
    targets,
    notices: [],
    accuracy: accuracy("0.6667"),
  },
  thresholds: { lower: -40, upper: 25 },
  ...over,
});

const SUGGEST: Record<string, string> = { "3-months": "3Y", "1-years": "5Y", "6-months": "3Y" };

function stub(over: (url: URL) => Record<string, unknown> = () => ({}), delayMs = 0) {
  const projections: URL[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const url = new URL(request.url);
      if (url.pathname === "/api/v1/valuation/suggested-period") {
        const key = `${url.searchParams.get("window")}-${url.searchParams.get("window_unit")}`;
        return json({ period: SUGGEST[key] ?? "1Y" });
      }
      if (url.pathname === "/api/v1/valuation/symbols/a/projection") {
        projections.push(url);
        if (delayMs && projections.length > 1) await new Promise((r) => setTimeout(r, delayMs));
        return json(projection(over(url)));
      }
      throw new Error(`unexpected request ${url.pathname}`);
    }),
  );
  return projections;
}

const open = (stale = false) =>
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <ValuationSection symbolId="a" stale={stale} />
    </QueryClientProvider>,
  );

const windowPreset = (name: string) =>
  within(screen.getByRole("group", { name: "Sell window presets" })).getByRole("button", { name });
const periodPreset = (name: string) =>
  within(screen.getByRole("group", { name: "Analysis period" })).getByRole("button", { name });

const text = (el: HTMLElement) => (el.textContent ?? "").replace(/\u00a0/g, " ");

describe("ValuationSection", () => {
  it("shows the label, limit price with its date, gauge score, and the advice notice", async () => {
    stub();
    open();
    const summary = await screen.findByRole("region", { name: "Valuation summary" });
    expect(text(summary)).toContain("Overpriced");
    expect(text(summary)).toContain("€ 104,80");
    expect(text(summary)).toContain("22 feb 2027");
    expect(text(summary)).toContain("€ 98,50");
    expect(text(summary)).toContain("€ 92,10");
    expect(text(summary)).toContain("Consensus of 3 models");
    const gauge = within(summary).getByRole("meter");
    expect(gauge).toHaveAttribute("aria-valuenow", "47");
    expect(gauge).toHaveAttribute("aria-valuemin", "-100");
    expect(gauge).toHaveAttribute("aria-valuemax", "100");
    expect(
      screen.getByText("Estimates based on historical prices, not investment advice."),
    ).toBeVisible();
  });

  it("places the gauge ticks at the stored thresholds and shows the label as a badge", async () => {
    stub();
    open();
    const summary = await screen.findByRole("region", { name: "Valuation summary" });
    const ticks = within(summary).getAllByTestId("gauge-threshold");
    expect(ticks.map((t) => t.style.left)).toEqual(["30%", "62.5%"]);
    expect(text(summary)).toContain("−40");
    expect(text(summary)).toContain("+25");
    expect(within(summary).getByText("Overpriced").closest("[data-label]")).toHaveAttribute(
      "data-label",
      "overpriced",
    );
  });

  it("clears the old data age and warnings while recalculating", async () => {
    stub(
      (url) =>
        url.searchParams.get("period") === "5Y"
          ? {}
          : {
              target_source: {
                default_model: null,
                label: "overpriced",
                score: 47,
                targets,
                notices: [{ kind: "targets_from_consensus", text: "Old warning" }],
                accuracy: accuracy("0.6667"),
              },
            },
      80,
    );
    open();
    expect(await screen.findByText("Old warning")).toBeVisible();
    fireEvent.click(periodPreset("5Y"));
    await screen.findByRole("group", { name: "Recalculating valuation" });
    expect(screen.queryByText("Old warning")).toBeNull();
    expect(screen.queryByTestId("valuation-data-age")).toBeNull();
    expect(await screen.findByTestId("valuation-data-age")).toBeVisible();
  });

  it("shows the advice notice even before the projection arrives", () => {
    stub();
    open();
    expect(
      screen.getByText("Estimates based on historical prices, not investment advice."),
    ).toBeVisible();
  });

  it("suggests a period for the window, selects it, and lets the owner override it", async () => {
    const calls = stub();
    open();
    await screen.findByRole("region", { name: "Valuation summary" });
    fireEvent.click(windowPreset("3M"));
    expect(await screen.findByText("Suggested for a 3-month window: 3Y")).toBeVisible();
    expect(periodPreset("3Y")).toHaveAttribute("aria-pressed", "true");

    fireEvent.click(periodPreset("5Y"));
    expect(periodPreset("5Y")).toHaveAttribute("aria-pressed", "true");
    expect(periodPreset("3Y")).toHaveAttribute("aria-pressed", "false");
    await waitFor(() => expect(calls.at(-1)?.searchParams.get("period")).toBe("5Y"));
  });

  it("requests the projection with the new window and no reload", async () => {
    const calls = stub();
    open();
    await screen.findByRole("region", { name: "Valuation summary" });
    expect(calls[0]?.searchParams.get("window")).toBe("1");
    expect(calls[0]?.searchParams.get("window_unit")).toBe("months");
    fireEvent.click(windowPreset("1Y"));
    await waitFor(() => expect(calls.at(-1)?.searchParams.get("window")).toBe("1"));
    await waitFor(() => expect(calls.at(-1)?.searchParams.get("window_unit")).toBe("years"));
    expect(calls.at(-1)?.searchParams.get("period")).toBeNull();
  });

  it("sends a custom analysis period as from and to", async () => {
    const calls = stub();
    open();
    await screen.findByRole("region", { name: "Valuation summary" });
    fireEvent.click(periodPreset("Custom"));
    fireEvent.change(screen.getByLabelText("From"), { target: { value: "2024-01-02" } });
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2026-11-20" } });
    fireEvent.click(screen.getByRole("button", { name: "Apply" }));
    await waitFor(() => expect(calls.at(-1)?.searchParams.get("from")).toBe("2024-01-02"));
    expect(calls.at(-1)?.searchParams.get("to")).toBe("2026-11-20");
    expect(calls.at(-1)?.searchParams.get("period")).toBeNull();
  });

  it("shows skeletons on the affected parts while recalculating", async () => {
    stub(() => ({}), 80);
    open();
    await screen.findByRole("region", { name: "Valuation summary" });
    fireEvent.click(periodPreset("5Y"));
    expect(await screen.findByRole("group", { name: "Recalculating valuation" })).toBeVisible();
    await waitFor(() =>
      expect(screen.queryByRole("group", { name: "Recalculating valuation" })).toBeNull(),
    );
  });

  it("renders table rows with values, No value with its reason, the touch chance, and the target source last", async () => {
    stub();
    open();
    const table = await screen.findByRole("table", { name: "Model comparison" });
    const rows = within(table).getAllByRole("row");
    expect(rows).toHaveLength(6); // header + 4 models + target source
    const trend = rows[1] as HTMLElement;
    expect(text(trend)).toContain("Log-linear trend channel");
    expect(text(trend)).toContain("€ 92,10");
    expect(text(trend)).toContain("€ 98,50");
    expect(text(trend)).toContain("€ 104,80");
    expect(text(trend)).toContain("47");
    const mc = rows[2] as HTMLElement;
    expect(text(mc)).toContain("—");
    expect(text(mc)).toContain("Chance to touch high: 38%");
    const tech = rows[4] as HTMLElement;
    expect(text(tech)).toContain("No value");
    expect(text(tech)).toContain("No targets for windows over 3 months");
    const last = rows[5] as HTMLElement;
    expect(text(last)).toContain("Consensus of 3 models");
    expect(text(last)).toContain("€ 104,80");
    expect(text(last)).toContain("47");
  });

  it("updates the accuracy column when the window changes, with the advice notice kept", async () => {
    const calls = stub((url) =>
      url.searchParams.get("window_unit") === "years"
        ? {
            models: models.map((m) => ({ ...m, accuracy: accuracy("0.5000") })),
            target_source: { ...projection().target_source, accuracy: accuracy("0.5000") },
          }
        : {},
    );
    open();
    const table = await screen.findByRole("table", { name: "Model comparison" });
    expect(text(table)).toContain("66,7%");
    fireEvent.click(windowPreset("1Y"));
    await waitFor(() => expect(text(screen.getByRole("table"))).toContain("50,0%"));
    expect(text(screen.getByRole("table"))).not.toContain("66,7%");
    expect(calls.at(-1)?.searchParams.get("window_unit")).toBe("years");
    expect(
      screen.getByText("Estimates based on historical prices, not investment advice."),
    ).toBeVisible();
  });

  it("renders the fallback notice and the too-few-data warning from the API", async () => {
    const withWarning = models.map((m) =>
      m.model === "trend_channel"
        ? {
            ...m,
            targets: null,
            score: null,
            no_value_reason: "Too few data points",
            warnings: [
              {
                kind: "too_few_points",
                have: 180,
                need: 250,
                text: "Only 180 daily closes in 6M — too few for the trend channel",
              },
            ],
          }
        : m,
    );
    stub(() => ({
      models: withWarning,
      target_source: {
        default_model: "trend_channel",
        label: "overpriced",
        score: 30,
        targets,
        accuracy: accuracy("0.6667"),
        notices: [
          {
            kind: "targets_from_consensus",
            model: "trend_channel",
            text: "Default model gives no value for this window; showing the consensus instead",
          },
        ],
      },
    }));
    open();
    expect(
      await screen.findByText(
        "Default model gives no value for this window; showing the consensus instead",
      ),
    ).toBeVisible();
    expect(screen.queryByText(/Default model:/)).toBeNull();
    expect(
      screen.getAllByText("Consensus of 3 models (fallback from Log-linear trend channel)").length,
    ).toBe(2);
    expect(
      screen.getByText("Only 180 daily closes in 6M — too few for the trend channel"),
    ).toBeVisible();
  });

  it("shows a stale-data badge when the API flags the data stale", async () => {
    stub(() => ({ data_age_seconds: 6 * 86_400 }));
    open(true);
    const badge = await screen.findByTestId("valuation-data-age");
    expect(badge).toHaveAttribute("data-stale", "true");
    expect(badge).toHaveTextContent("Stale");
    expect(badge).toHaveTextContent("6 d old");
  });

  it("does not flag an old close as stale unless the API says so", async () => {
    stub(() => ({ data_age_seconds: 6 * 86_400 }));
    open();
    const badge = await screen.findByTestId("valuation-data-age");
    expect(badge).toHaveAttribute("data-stale", "false");
  });

  it("toggling a model in the legend hides its band, and Show as table lists the band values", async () => {
    stub();
    open();
    expect(await screen.findByTestId("chart")).toHaveTextContent("hidden: bands:2");
    fireEvent.click(screen.getByRole("checkbox", { name: "Monte Carlo (GBM)" }));
    expect(screen.getByTestId("chart")).toHaveTextContent("hidden:monte_carlo");
    fireEvent.click(screen.getByRole("button", { name: "Show as table" }));
    const bands = screen.getByRole("table", { name: "Projected bands" });
    expect(text(bands)).toContain("Target source");
    expect(text(bands)).toContain("€ 104,80");
    expect(text(bands)).toContain("22 feb 2027");
  });

  it("shows the problem detail when the projection fails", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = new URL(input instanceof Request ? input.url : String(input));
        if (url.pathname.endsWith("suggested-period")) return json({ period: "1Y" });
        return json({ detail: "No prices yet.", status: 404, instance: "x" }, 404);
      }),
    );
    open();
    expect(await screen.findByRole("alert")).toHaveTextContent("No prices yet.");
  });
});
