import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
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

const accuracy = (hit: string, over: Record<string, unknown> = {}) => ({
  status: "measured",
  hit_rate: hit,
  median_error: "-0.0180",
  median_abs_error: "0.0415",
  samples: 1008,
  min_samples: 20,
  reason: null,
  ...over,
});

const targets = { low: "90.0800", fair: "97.7500", high: "104.8000" };
const models = [
  {
    model: "trend_channel",
    model_name: "Log-linear trend channel",
    score: 54,
    label: "overpriced",
    targets: { low: "84.7000", fair: "92.8000", high: "101.7000" },
  },
  {
    model: "monte_carlo",
    model_name: "Monte Carlo (GBM)",
    score: null,
    label: null,
    targets: { low: "89.3000", fair: "99.9000", high: "111.6000" },
    touch_probability: "0.1923",
  },
  {
    model: "record_high",
    model_name: "Record high / drawdown",
    score: -40,
    label: "underpriced",
    targets: { low: "94.0000", fair: "101.1000", high: "103.8000" },
  },
  {
    model: "technical",
    model_name: "Technical indicators",
    score: 16,
    label: "on_price",
    targets: null,
    no_value_reason: "No targets for windows over 3 months",
    accuracy: {
      status: "not_applicable",
      hit_rate: null,
      median_error: null,
      median_abs_error: null,
      samples: null,
      min_samples: 20,
      reason: "No targets for windows over 3 months",
    },
  },
].map((m) => ({
  touch_probability: null,
  no_value_reason: null,
  warnings: [],
  accuracy: accuracy("0.4100"),
  ...m,
}));

const source = {
  default_model: null,
  label: "overpriced",
  score: 47,
  targets,
  notices: [],
  accuracy: accuracy("0.4700"),
  high_vs_last_close: "0.0660",
  summary: "equal weights, Monte Carlo not in the score",
};

const projection = (over: Record<string, unknown> = {}) => ({
  symbol_id: "a",
  currency: "EUR",
  last_price_date: "2026-11-21",
  window_end: "2027-02-22",
  window: { amount: 3, unit: "months" },
  period: { start: "2023-11-22", end: "2026-11-21" },
  period_preset: "3Y",
  suggested_period: "3Y",
  data_age_seconds: 7200,
  history: [
    { date: "2026-11-20", close: "97.8500" },
    { date: "2026-11-21", close: "98.3100" },
  ],
  bands: [
    {
      model: null,
      start_date: "2026-11-21",
      end_date: "2027-02-22",
      start_price: "98.3100",
      ...targets,
    },
    {
      model: "trend_channel",
      start_date: "2026-11-21",
      end_date: "2027-02-22",
      start_price: "98.3100",
      ...models[0].targets,
    },
  ],
  models,
  consensus: {
    models_used: ["trend_channel", "monte_carlo", "record_high", "technical"],
    score: 47,
    targets,
  },
  target_source: source,
  thresholds: { lower: -33, upper: 33 },
  ...over,
});

const SUGGEST: Record<string, string> = { "3-months": "3Y", "1-years": "MAX", "6-months": "3Y" };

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

function open() {
  const root = createRootRoute({ component: () => <ValuationSection symbolId="a" /> });
  const router = createRouter({
    routeTree: root,
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  return render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

const text = (el: HTMLElement) => (el.textContent ?? "").replace(/\u00a0/g, " ");
const card = (name: string) => screen.getByRole("region", { name });
const controls = () => card("Valuation inputs");
const periods = () => within(controls()).getByRole("radiogroup", { name: "Analysis period" });
const period = (name: string) => within(periods()).getByRole("radio", { name });
const units = () => within(controls()).getByRole("radiogroup", { name: "Unit" });
/** Waits until the first projection is drawn. */
const loaded = () => screen.findByRole("meter", { name: "Valuation score" });

describe("ValuationSection controls", () => {
  it("opens on a 3-month window and shows its end date and the help line", async () => {
    const calls = stub();
    open();
    await loaded();
    expect(calls[0]?.searchParams.get("window")).toBe("3");
    expect(calls[0]?.searchParams.get("window_unit")).toBe("months");
    const inputs = controls();
    expect(within(inputs).getByText("Sell within")).toBeVisible();
    expect(within(inputs).getByLabelText("Number of weeks, months or years")).toHaveValue("3");
    expect(within(units()).getByRole("radio", { name: "months" })).toHaveAttribute(
      "aria-checked",
      "true",
    );
    expect(text(inputs)).toContain("ends 22 feb 2027");
    expect(
      within(inputs).getByText("Counted from today. Targets apply to the end date."),
    ).toBeVisible();
    // No window presets (VA-07).
    expect(within(inputs).queryByRole("button", { name: "1M" })).toBeNull();
  });

  it("suggests a period for the window, marks it, and lets the owner override and undo it", async () => {
    const calls = stub();
    open();
    await loaded();
    expect(await within(controls()).findByText("Suggested for a 3-month window: 3Y")).toBeVisible();
    expect(period("3Y")).toHaveAttribute("aria-checked", "true");
    expect(period("3Y")).toHaveAttribute("data-suggested", "true");
    expect(
      within(periods())
        .getAllByRole("radio")
        .map((r) => r.textContent),
    ).toEqual(["6M", "1Y", "3Y", "5Y", "10Y", "Max", "Custom"]);

    fireEvent.click(period("5Y"));
    expect(period("5Y")).toHaveAttribute("aria-checked", "true");
    await waitFor(() => expect(calls.at(-1)?.searchParams.get("period")).toBe("5Y"));
    expect(
      within(controls()).getByText("Suggested for a 3-month window: 3Y. You chose 5Y."),
    ).toBeVisible();

    fireEvent.click(within(controls()).getByRole("button", { name: "Use 3Y" }));
    expect(period("3Y")).toHaveAttribute("aria-checked", "true");
    expect(within(controls()).queryByRole("button", { name: "Use 3Y" })).toBeNull();
    await waitFor(() => expect(calls.at(-1)?.searchParams.get("period")).toBeNull());
  });

  it("changes the unit, asks again with no period, and names a Max suggestion by its label", async () => {
    const calls = stub();
    open();
    await loaded();
    fireEvent.change(within(controls()).getByLabelText("Number of weeks, months or years"), {
      target: { value: "1" },
    });
    fireEvent.click(within(units()).getByRole("radio", { name: "years" }));
    await waitFor(() => expect(calls.at(-1)?.searchParams.get("window_unit")).toBe("years"));
    expect(calls.at(-1)?.searchParams.get("window")).toBe("1");
    expect(calls.at(-1)?.searchParams.get("period")).toBeNull();
    expect(await within(controls()).findByText("Suggested for a 1-year window: Max")).toBeVisible();
  });

  it("sends a custom analysis period as from and to", async () => {
    const calls = stub();
    open();
    await loaded();
    fireEvent.click(period("Custom"));
    fireEvent.change(screen.getByLabelText("From"), { target: { value: "2024-01-02" } });
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2026-11-20" } });
    fireEvent.click(screen.getByRole("button", { name: "Apply" }));
    await waitFor(() => expect(calls.at(-1)?.searchParams.get("from")).toBe("2024-01-02"));
    expect(calls.at(-1)?.searchParams.get("to")).toBe("2026-11-20");
    expect(calls.at(-1)?.searchParams.get("period")).toBeNull();
  });

  it("refuses a From after the To: the field says so and Apply stays off", async () => {
    const calls = stub();
    open();
    await loaded();
    const before = calls.length;
    fireEvent.click(period("Custom"));
    fireEvent.change(screen.getByLabelText("From"), { target: { value: "2026-11-20" } });
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2024-01-02" } });

    expect(screen.getByLabelText("From")).toHaveAccessibleDescription(
      "From must be on or before To.",
    );
    expect(screen.getByLabelText("From")).toBeInvalid();
    expect(screen.getByRole("button", { name: "Apply" })).toBeDisabled();
    expect(calls).toHaveLength(before);

    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2026-11-20" } });
    expect(screen.getByRole("button", { name: "Apply" })).toBeEnabled();
    expect(screen.getByLabelText("From")).not.toBeInvalid();
  });

  it("compares From and To as dates, not text: a six-digit year is after 2026", async () => {
    stub();
    open();
    await loaded();
    fireEvent.click(period("Custom"));
    fireEvent.change(screen.getByLabelText("From"), { target: { value: "100000-01-01" } });
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2026-01-01" } });

    expect(screen.getByLabelText("From")).toBeInvalid();
    expect(screen.getByRole("button", { name: "Apply" })).toBeDisabled();
  });

  it("keeps From, To and Apply on one top line when the From error shows", async () => {
    stub();
    open();
    await loaded();
    fireEvent.click(period("Custom"));
    fireEvent.change(screen.getByLabelText("From"), { target: { value: "2026-11-20" } });
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2024-01-02" } });

    const row = screen.getByRole("button", { name: "Apply" }).parentElement;
    expect(row).toHaveClass("items-start");
    expect(row).not.toHaveClass("items-end");
  });

  it("goes back from custom dates to the suggested period and closes From and To", async () => {
    const calls = stub();
    open();
    await loaded();
    fireEvent.click(period("Custom"));
    fireEvent.change(screen.getByLabelText("From"), { target: { value: "2024-01-02" } });
    fireEvent.change(screen.getByLabelText("To"), { target: { value: "2026-11-20" } });
    fireEvent.click(screen.getByRole("button", { name: "Apply" }));
    await waitFor(() => expect(calls.at(-1)?.searchParams.get("from")).toBe("2024-01-02"));

    fireEvent.click(await within(controls()).findByRole("button", { name: "Use 3Y" }));
    expect(period("3Y")).toHaveAttribute("aria-checked", "true");
    expect(period("Custom")).toHaveAttribute("aria-checked", "false");
    expect(screen.queryByLabelText("From")).toBeNull();
    expect(screen.queryByLabelText("To")).toBeNull();
  });

  it("closes the custom dates when the sell window changes", async () => {
    stub();
    open();
    await loaded();
    fireEvent.click(period("Custom"));
    expect(screen.getByLabelText("From")).toBeVisible();
    fireEvent.click(within(units()).getByRole("radio", { name: "weeks" }));
    expect(screen.queryByLabelText("From")).toBeNull();
    expect(period("Custom")).toHaveAttribute("aria-checked", "false");
  });

  it("says what it is updating while it recalculates", async () => {
    stub(() => ({}), 80);
    open();
    await loaded();
    fireEvent.click(period("5Y"));
    expect(
      await within(controls()).findByText("Updating targets, score and accuracy for 5Y…"),
    ).toHaveAttribute("role", "status");
    await waitFor(() => expect(within(controls()).queryByText(/Updating targets/)).toBeNull());
  });
});

describe("ValuationSection summary cards", () => {
  it("shows the score card: period, filled badge, kpi score, gauge and what the score means", async () => {
    stub();
    open();
    await loaded();
    const score = card("Valuation score");
    expect(within(score).getByText("Valuation score · 3Y")).toBeVisible();
    expect(within(score).getByText("Overpriced").closest("[data-label]")).toHaveAttribute(
      "data-solid",
      "true",
    );
    expect(within(score).getByText("+47", { selector: "[data-kpi]" })).toBeVisible();
    expect(within(score).getByRole("meter")).toHaveAttribute("aria-valuetext", "+47, overpriced");
    expect(
      within(score).getByText(
        "Score of the target source (Consensus of 4 models). Above +33 is overpriced: the price is high compared with its own history, a good moment to sell.",
      ),
    ).toBeVisible();
  });

  it("shows the limit card: the high by its date, the API's gap to the last close, fair, low and the source", async () => {
    stub();
    open();
    await loaded();
    const limit = card("Suggested limit sell price");
    expect(text(limit)).toContain("€ 104,80by 22 feb 2027");
    expect(text(limit)).toContain(
      "The high target. +6,60% above the last close of € 98,31 (21 nov 2026).",
    );
    expect(text(limit)).toContain("Fair€ 97,75expected price");
    expect(text(limit)).toContain("Low€ 90,08bad case");
    expect(text(limit)).toContain(
      "Target source: Consensus of 4 models · equal weights, Monte Carlo not in the score",
    );
    expect(within(limit).getByRole("link", { name: "Valuation settings" })).toHaveAttribute(
      "href",
      "/settings?section=valuation",
    );
    expect(
      within(limit).getByRole("button", { name: "What is the suggested limit sell price?" }),
    ).toBeVisible();
    expect(within(limit).getByRole("note")).toHaveTextContent(
      "Estimates based on historical prices, not investment advice.",
    );
  });

  it("says when the high target sits below the last close", async () => {
    stub(() => ({ target_source: { ...source, high_vs_last_close: "-0.0125" } }));
    open();
    await loaded();
    expect(text(card("Suggested limit sell price"))).toContain(
      "The high target. 1,25% below the last close of € 98,31 (21 nov 2026).",
    );
  });

  it("says there are no targets when the target source has none", async () => {
    stub(() => ({
      target_source: {
        ...source,
        targets: null,
        high_vs_last_close: null,
        score: null,
        label: null,
      },
    }));
    open();
    await loaded();
    expect(
      within(card("Suggested limit sell price")).getByText("No targets for this window."),
    ).toBeVisible();
    expect(within(card("Valuation score")).getByText("No score for this window.")).toBeVisible();
  });

  it("keeps the advice notice at the foot of the page, also before the projection arrives", async () => {
    stub();
    open();
    expect((await screen.findAllByRole("note")).at(-1)).toHaveTextContent(
      "Estimates based on historical prices, not investment advice.",
    );
  });
});

describe("ValuationSection alerts", () => {
  const short = (have: number, need: number) => [
    { kind: "too_few_data", have, need, text: "ignored" },
  ];
  const fewData = () => ({
    period_preset: "6M",
    suggested_period: "1Y",
    period: { start: "2026-05-22", end: "2026-11-21" },
    models: models.map((m) =>
      m.model === "monte_carlo"
        ? m
        : {
            ...m,
            targets: m.targets ?? targets,
            no_value_reason: null,
            warnings: short(127, m.model === "technical" ? 200 : 250),
          },
    ),
  });

  it("warns inside the controls card when the period holds too few closes, with a way back", async () => {
    const calls = stub((url) => (url.searchParams.get("period") === "6M" ? fewData() : {}));
    open();
    await loaded();
    fireEvent.click(period("6M"));
    const title = await within(controls()).findByText(
      "Only 127 daily closes in 6M: too few for three models",
    );
    const alert = title.closest("[data-tone]") as HTMLElement;
    expect(alert).toHaveAttribute("data-tone", "warning");
    expect(text(alert)).toContain(
      "Log-linear trend channel and Record high / drawdown need 250, Technical indicators needs 200. Their targets are shown but may be unstable. Choose 1Y or longer for a reliable result.",
    );
    const table = within(card("Model comparison")).getByRole("table");
    expect(within(table).getAllByText("Too few data: 127 of 250 closes needed")).toHaveLength(2);
    expect(within(table).getByText("Too few data: 127 of 200 closes needed")).toBeVisible();

    fireEvent.click(within(alert).getByRole("button", { name: "Use 1Y" }));
    await waitFor(() => expect(calls.at(-1)?.searchParams.get("period")).toBeNull());
  });

  it("explains a default model that falls back to the consensus, with the settings link", async () => {
    stub(() => ({
      target_source: {
        ...source,
        default_model: "technical",
        summary: "your default model, Technical indicators, gives no value for this window",
        notices: [{ kind: "targets_from_consensus", model: "technical", text: "ignored" }],
      },
    }));
    open();
    const title = await screen.findByText(
      "Default model gives no value for this window; showing the consensus instead.",
    );
    const alert = title.closest("[data-tone]") as HTMLElement;
    expect(alert).toHaveAttribute("data-tone", "info");
    expect(text(alert)).toContain(
      "Your default model, Technical indicators, gives no targets for this window. No targets for windows over 3 months. Targets below come from the consensus of the other models.",
    );
    expect(within(alert).getByRole("link", { name: "Valuation settings" })).toBeVisible();
    expect(text(card("Suggested limit sell price"))).toContain(
      "Target source: Consensus of 4 models (fallback) · your default model, Technical indicators, gives no value for this window",
    );
    const tech = within(card("Model comparison")).getByRole("row", {
      name: /^Technical indicators/,
    });
    expect(text(tech)).toContain("No targets for windows over 3 months · your default model");
  });
});

describe("ValuationSection chart card", () => {
  it("has a heading, its help, a Chart / Show as table switch and a legend of toggles", async () => {
    stub();
    open();
    await loaded();
    const chart = card("Price and targets");
    expect(within(chart).getByRole("heading", { name: "Price and targets" })).toBeVisible();
    expect(
      within(chart).getByText(
        "Daily close over the 3Y analysis period. Bands run from today to 22 feb 2027, the end of the 3-month sell window.",
      ),
    ).toBeVisible();
    const legend = within(chart).getByRole("group", { name: "Models shown in the chart" });
    expect(text(legend)).toMatch(/^Price/);
    expect(text(legend)).toMatch(/Consensus of 4 modelstarget$/);
    const tech = within(legend).getByRole("button", { name: /Technical indicators/ });
    expect(tech).toBeDisabled();
    expect(tech).toHaveAttribute("aria-pressed", "false");
    expect(tech).toHaveTextContent("· no targets");

    expect(await within(chart).findByTestId("chart")).toHaveTextContent("hidden: bands:2");
    const mc = within(legend).getByRole("button", { name: "Monte Carlo (GBM)" });
    expect(mc).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(mc);
    expect(mc).toHaveAttribute("aria-pressed", "false");
    expect(within(chart).getByTestId("chart")).toHaveTextContent("hidden:monte_carlo");
  });

  it("shows the targets and the closes of the period as tables", async () => {
    stub();
    open();
    await loaded();
    const chart = card("Price and targets");
    fireEvent.click(
      within(within(chart).getByRole("radiogroup", { name: "View" })).getByRole("radio", {
        name: "Show as table",
      }),
    );
    const targetsTable = within(chart).getByRole("table", { name: "Targets on 22 feb 2027" });
    const rows = within(targetsTable).getAllByRole("row").map(text);
    expect(rows[0]).toBe("ModelLowFairHigh");
    expect(rows[4]).toBe("Technical indicators———");
    expect(rows[5]).toBe("Consensus of 4 models€ 90,08€ 97,75€ 104,80");
    const closes = within(chart).getByRole("table", { name: "Price history (3Y)" });
    expect(within(closes).getAllByRole("row").map(text).slice(1)).toEqual([
      "21 nov 2026€ 98,31",
      "20 nov 2026€ 97,85",
    ]);
  });
});

describe("ValuationSection model comparison", () => {
  const row = (name: RegExp) =>
    within(within(card("Model comparison")).getByRole("table")).getByRole("row", { name });

  it("has a heading, its help line and the designed columns", async () => {
    stub();
    open();
    await loaded();
    const comparison = card("Model comparison");
    expect(
      within(comparison).getByText(
        "Targets on 22 feb 2027 for a 3-month sell window, learned from the 3Y analysis period. Accuracy tests the same models on past 3-month windows in that period.",
      ),
    ).toBeVisible();
    const table = within(comparison).getByRole("table", {
      name: "Target prices, score and accuracy per model, with the target source in the last row",
    });
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((h) => text(h).trim()),
    ).toEqual([
      "Model",
      "Low",
      "Fair",
      "High",
      "Range vs last close",
      "Score",
      "Hit rate",
      "Median error",
      "Samples",
    ]);
    expect(
      within(table).getByRole("button", { name: "What are hit rate and median error?" }),
    ).toBeVisible();
    expect(text(comparison)).toContain(
      "Hit rate: how often, on past dates in the 3Y period, the price reached the model's high within 3 months.",
    );
  });

  it("shows each model's prices, its own label and score, and the accuracy figures", async () => {
    stub();
    open();
    await loaded();
    const trend = row(/^Log-linear/);
    expect(text(trend)).toContain("€ 84,70€ 92,80€ 101,70");
    expect(within(trend).getByText("Overpriced").closest("[data-label]")).toHaveTextContent(
      "Overpriced+54",
    );
    expect(text(trend)).toContain("41%−1,8%1.008");
    const record = row(/^Record high/);
    expect(within(record).getByText("Underpriced").closest("[data-label]")).toHaveTextContent(
      "Underpriced−40",
    );
  });

  it("gives Monte Carlo its touch chance and a score cell that says it adds targets only", async () => {
    stub();
    open();
    await loaded();
    const mc = row(/^Monte Carlo/);
    expect(text(mc)).toContain("Chance to touch the high within 3 months: 19%");
    expect(within(mc).getByLabelText("No score")).toHaveTextContent("—");
    expect(within(mc).getByText("adds targets only")).toBeVisible();
  });

  it("says nothing about targets only under a model that has targets but too few data to score", async () => {
    stub(() => ({
      models: models.map((m) =>
        m.model === "technical"
          ? { ...m, score: null, label: null, targets, no_value_reason: null }
          : m,
      ),
    }));
    open();
    await loaded();
    const technical = row(/^Technical indicators/);
    expect(within(technical).getByLabelText("No score")).toHaveTextContent("—");
    expect(within(technical).queryByText("adds targets only")).toBeNull();
  });

  it("shows — in each price cell of a model with no targets, the reason under its name, and n/a accuracy", async () => {
    stub();
    open();
    await loaded();
    const cells = within(row(/^Technical indicators/))
      .getAllByRole("cell")
      .map((c) => text(c));
    expect(cells[0]).toContain("No targets for windows over 3 months");
    expect(cells.slice(1, 4)).toEqual(["—", "—", "—"]);
    expect(cells.slice(-3)).toEqual(["n/a", "n/a", "—"]);
  });

  it("says how many samples there are and how many are needed when history is short", async () => {
    stub(() => ({
      models: models.map((m) =>
        m.model === "monte_carlo"
          ? {
              ...m,
              accuracy: accuracy("0", {
                status: "not_enough_history",
                hit_rate: null,
                median_error: null,
                median_abs_error: null,
                samples: 13,
              }),
            }
          : m,
      ),
    }));
    open();
    await loaded();
    const cells = within(row(/^Monte Carlo/))
      .getAllByRole("cell")
      .map((c) => text(c));
    expect(cells.slice(-3)).toEqual(["Not enough history", "—", "13 of 20"]);
  });

  it("lets the too-few-data badge and 'Not enough history' wrap, so the table fits its card", async () => {
    stub(() => ({
      models: models.map((m) =>
        m.model === "technical"
          ? {
              ...m,
              warnings: [{ kind: "too_few_data", have: 132, need: 200 }],
              accuracy: accuracy("0", {
                status: "not_enough_history",
                hit_rate: null,
                median_error: null,
                median_abs_error: null,
                samples: 13,
              }),
            }
          : m,
      ),
    }));
    open();
    await loaded();
    const technical = row(/^Technical indicators/);
    const badge = within(technical).getByText(/Too few data: 132 of 200/);
    const history = within(technical).getByText("Not enough history");
    // jsdom has no layout; the screenshot step measures the real overflow at 1440px.
    for (const el of [badge, history]) {
      expect(el.className).toContain("whitespace-normal");
      expect(el.className).not.toContain("whitespace-nowrap");
    }
  });

  it("ends with the target source row: its name, target tag, summary, label and accuracy", async () => {
    stub();
    open();
    await loaded();
    const rows = within(within(card("Model comparison")).getByRole("table")).getAllByRole("row");
    const last = rows.at(-1) as HTMLElement;
    expect(rows).toHaveLength(6);
    expect(last).toHaveAttribute("data-emphasis", "target");
    expect(text(last)).toContain("Consensus of 4 modelstarget");
    expect(text(last)).toContain("Equal weights, Monte Carlo not in the score");
    expect(text(last)).toContain("€ 90,08€ 97,75€ 104,80");
    expect(within(last).getByText("Overpriced").closest("[data-label]")).toHaveTextContent(
      "Overpriced+47",
    );
    expect(text(last)).toContain("47%−1,8%1.008");
  });
});

describe("ValuationSection states", () => {
  it("shows skeleton cards on first load", async () => {
    stub();
    open();
    expect(await screen.findByRole("group", { name: "Loading valuation" })).toBeVisible();
    await loaded();
    expect(screen.queryByRole("group", { name: "Loading valuation" })).toBeNull();
  });

  it("keeps the headers, the legend and the advice while it recalculates, and clears the alerts", async () => {
    stub(
      (url) =>
        url.searchParams.get("period") === "5Y"
          ? {}
          : {
              target_source: {
                ...source,
                default_model: "technical",
                notices: [{ kind: "targets_from_consensus", model: "technical", text: "x" }],
              },
            },
      80,
    );
    open();
    expect(await screen.findByText(/Default model gives no value/)).toBeVisible();
    fireEvent.click(period("5Y"));
    await within(controls()).findByText(/Updating targets/);
    expect(screen.queryByText(/Default model gives no value/)).toBeNull();
    expect(card("Valuation score")).toHaveAttribute("aria-busy", "true");
    expect(card("Suggested limit sell price")).toHaveTextContent(
      "Estimates based on historical prices, not investment advice.",
    );
    expect(
      within(card("Price and targets")).getByRole("group", { name: "Models shown in the chart" }),
    ).toBeVisible();
    const comparison = card("Model comparison");
    expect(comparison).toHaveAttribute("aria-busy", "true");
    expect(within(comparison).getAllByRole("columnheader")).toHaveLength(9);
    await loaded();
    await waitFor(() => expect(card("Model comparison")).not.toHaveAttribute("aria-busy"));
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
