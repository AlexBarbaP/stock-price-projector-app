import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import {
  getSuggestedPeriodOptions,
  getSuggestedPeriodQueryKey,
  listLabelsOptions,
} from "@/api/generated/@tanstack/react-query.gen";
import type { ValuationSettingsResponse } from "@/api/generated";
import { App } from "@/App";
import { createAppRouter } from "@/router";

const json = (body: unknown, status = 200, type = "application/json") =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": type } });

const problem = (errors: { loc: string[]; msg: string }[]) =>
  json(
    {
      type: "about:blank",
      title: "Unprocessable",
      status: 422,
      detail: "invalid",
      instance: "/api/v1/valuation/settings",
      errors: errors.map((e) => ({ ...e, type: "value_error" })),
    },
    422,
    "application/problem+json",
  );

const share = (targets: string, score: string) => ({ targets, score });

const SETTINGS: ValuationSettingsResponse = {
  settings_version: 3,
  default_model: null,
  weights: {
    trend_channel: "33.34",
    monte_carlo: "0.00",
    record_high: "33.33",
    technical: "33.33",
  },
  weight_total: "100.00",
  weight_shares: {
    trend_channel: share("0.3333", "0.3333"),
    monte_carlo: share("0.0000", "0.0000"),
    record_high: share("0.3333", "0.3333"),
    technical: share("0.3333", "0.3333"),
  },
  weight_share_total: share("1.0000", "1.0000"),
  thresholds: { lower: -33, upper: 33 },
  parameters: {
    trend_channel_k: 1,
    monte_carlo_paths: 10000,
    technical: {
      bollinger_length: 20,
      bollinger_width: 2.5,
      rsi_length: 14,
      moving_average_length: 50,
    },
  },
  period_rule: {
    steps: [
      { max_days: 30.4375, period: "1Y" },
      { max_days: 182.625, period: "3Y" },
    ],
    longer: "MAX",
  },
  period_rule_labels: {
    steps: ["Up to 1 month", "Up to 6 months"],
    longer: "Longer than 6 months",
  },
  min_points: { trend_channel: 250, monte_carlo: 60, record_high: 250, technical: 200 },
  model_names: {
    trend_channel: "Log-linear trend channel",
    monte_carlo: "Monte Carlo (GBM)",
    record_high: "Record high / drawdown",
    technical: "Technical indicators",
  },
};

const DEFAULTS: ValuationSettingsResponse = {
  ...SETTINGS,
  settings_version: 4,
  weights: {
    trend_channel: "25.00",
    monte_carlo: "25.00",
    record_high: "25.00",
    technical: "25.00",
  },
  thresholds: { lower: -33, upper: 33 },
  parameters: { ...SETTINGS.parameters, trend_channel_k: 1 },
};

type Options = {
  stored?: ValuationSettingsResponse;
  get?: () => Response | Promise<Response>;
  put?: (body: unknown) => Response;
};

function renderSection({ stored = SETTINGS, get, put }: Options = {}) {
  const puts: unknown[] = [];
  const resets: number[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const key = `${request.method} ${new URL(request.url).pathname}`;
      if (key === "GET /api/v1/auth/session") return json({ identifier: "owner@example.com" });
      if (key === "GET /api/v1/system/status") return json({ status: "ok" });
      if (key === "GET /api/v1/valuation/settings") return get ? get() : json(stored);
      if (key === "GET /api/v1/valuation/labels") return json({ items: [], next_cursor: null });
      if (key === "GET /api/v1/valuation/suggested-period") return json({ period: "1Y" });
      if (key === "PUT /api/v1/valuation/settings") {
        const body: unknown = await request.json();
        puts.push(body);
        return put ? put(body) : json({ ...stored, settings_version: stored.settings_version + 1 });
      }
      if (key === "POST /api/v1/valuation/settings/reset") {
        resets.push(1);
        return json(DEFAULTS);
      }
      throw new Error(`unexpected request ${key}`);
    }),
  );
  const router = createAppRouter(
    createMemoryHistory({ initialEntries: ["/settings?section=valuation"] }),
  );
  render(<App router={router} />);
  return { puts, resets, router };
}

const card = () => screen.getByRole("region", { name: "Valuation" });
const saveButton = () => screen.getByRole("button", { name: "Save valuation settings" });
const saved = () => screen.findByText("Valuation settings are in effect.");
type Body = {
  weights: Record<string, string>;
  thresholds: { lower: number; upper: number };
  default_model: string | null;
  period_rule: unknown;
  parameters: { trend_channel_k: number; monte_carlo_paths: number };
};

function choose(combobox: HTMLElement, option: string) {
  fireEvent.keyDown(combobox, { key: "Enter" });
  fireEvent.click(screen.getByRole("option", { name: option }));
}

describe("Valuation settings section", () => {
  it("is one card with one title and the design's description", async () => {
    renderSection();
    await screen.findByLabelText("Weight for Log-linear trend channel");

    expect(within(card()).getAllByRole("heading", { level: 2 })[0]).toHaveTextContent("Valuation");
    expect(
      within(card()).getByText(
        "How target prices, valuation scores and labels are computed. Changes apply everywhere, including the withdrawal plan.",
      ),
    ).toBeVisible();
    expect(screen.getByRole("group", { name: "Target source" })).toBeVisible();
    for (const legend of [
      "Label thresholds",
      "Suggested analysis period",
      "Model parameters",
      "Minimum data points",
    ]) {
      expect(screen.getByRole("group", { name: legend })).toBeVisible();
    }
  });

  it("offers the target source as two radio cards with their descriptions", async () => {
    renderSection();

    const consensus = await screen.findByRole("radio", { name: "Consensus" });
    expect(consensus).toBeChecked();
    expect(consensus).toHaveAccessibleDescription(/Weighted average of the models/);
    expect(screen.getByRole("radio", { name: "Default model" })).toHaveAccessibleDescription(
      /Falls back to the consensus/,
    );
  });

  it("shows the weights table with the API's shares, Monte Carlo out of the score, and the total", async () => {
    renderSection();
    const table = await screen.findByRole("table", { name: "Consensus weights" });

    const rows = within(table).getAllByRole("row");
    expect(rows.map((r) => r.textContent)).toEqual([
      "ModelWeightIn the targetsIn the score",
      "Log-linear trend channel%33,3%33,3%",
      "Monte Carlo (GBM)%0,0%0,0% (no score)",
      "Record high / drawdown%33,3%33,3%",
      "Technical indicators%33,3%33,3%",
      "Total100%100,0%100,0%",
    ]);
    expect(screen.getByLabelText("Weight for Monte Carlo (GBM)")).toBeEnabled();
    const headers = within(table)
      .getAllByRole("columnheader")
      .map((h) => h.textContent);
    const trendCells = (rows[1] as HTMLTableRowElement).cells;
    expect(headers[2]).toBe("In the targets");
    expect(trendCells[2]).toHaveTextContent("33,3%");
    expect(trendCells[1]).toHaveTextContent("%");
    expect(screen.getByLabelText("Weight for Log-linear trend channel")).toHaveValue("33,34");
    expect(screen.getByRole("status")).toHaveTextContent(
      "Monte Carlo gives targets but no score, so its share of the score is always 0",
    );
  });

  it("names every model as the API names it", async () => {
    renderSection({
      stored: {
        ...SETTINGS,
        model_names: { ...SETTINGS.model_names, technical: "Technical (from the API)" },
      },
    });

    expect(await screen.findByLabelText("Weight for Technical (from the API)")).toBeVisible();
    expect(screen.getAllByText("Technical (from the API)").length).toBeGreaterThan(1);
    expect(screen.queryByText("Technical indicators")).toBeNull();
  });

  it("says the shares apply on save only while a weight is being edited", async () => {
    renderSection();
    fireEvent.change(await screen.findByLabelText("Weight for Monte Carlo (GBM)"), {
      target: { value: "10" },
    });

    expect(await screen.findByText("Applies when you save.")).toBeVisible();
  });

  it("shows no apply hint while no weight is edited", async () => {
    renderSection();
    await screen.findByLabelText("Weight for Monte Carlo (GBM)");

    expect(screen.queryByText("Applies when you save.")).toBeNull();
  });

  it("keeps the stored Monte Carlo weight when saving", async () => {
    const stored = {
      ...SETTINGS,
      weights: {
        trend_channel: "25.00",
        monte_carlo: "25.00",
        record_high: "25.00",
        technical: "25.00",
      },
    };
    const { puts } = renderSection({ stored });
    expect(await screen.findByLabelText("Weight for Monte Carlo (GBM)")).toHaveValue("25");

    fireEvent.click(saveButton());

    await saved();
    expect((puts[0] as Body).weights.monte_carlo).toBe("25");
  });

  it("saves the typed percentages unchanged once they total 100", async () => {
    const { puts } = renderSection();
    fireEvent.change(await screen.findByLabelText("Weight for Monte Carlo (GBM)"), {
      target: { value: "0,5" },
    });
    fireEvent.change(screen.getByLabelText("Weight for Technical indicators"), {
      target: { value: "32,83" },
    });

    fireEvent.click(saveButton());

    await saved();
    expect((puts[0] as Body).weights).toEqual({
      trend_channel: "33.34",
      monte_carlo: "0.5",
      record_high: "33.33",
      technical: "32.83",
    });
  });

  it("disables Save with the error until the weights total 100, and counts the typed total", async () => {
    renderSection();
    const table = await screen.findByRole("table", { name: "Consensus weights" });
    expect(within(table).queryByText("Weights must total 100%")).toBeNull();
    expect(saveButton()).toBeEnabled();

    fireEvent.change(screen.getByLabelText("Weight for Monte Carlo (GBM)"), {
      target: { value: "5" },
    });

    expect(within(table).getByText("Weights must total 100%")).toBeVisible();
    expect(within(table).getByText("105%")).toBeVisible();
    expect(saveButton()).toBeDisabled();

    fireEvent.change(screen.getByLabelText("Weight for Monte Carlo (GBM)"), {
      target: { value: "0" },
    });

    expect(within(table).queryByText("Weights must total 100%")).toBeNull();
    expect(saveButton()).toBeEnabled();
  });

  it("loads the numbers in Dutch format and saves the full document", async () => {
    const { puts } = renderSection();

    expect(await screen.findByLabelText("Paths")).toHaveValue("10.000");
    expect(screen.getByLabelText("Band width k")).toHaveValue("1,0");
    expect(screen.getByLabelText("Bollinger width (σ)")).toHaveValue("2,5");
    expect(screen.getByLabelText("Overpriced above")).toHaveValue("+33");
    expect(screen.getByLabelText("Underpriced below")).toHaveValue("−33");
    expect(screen.getByLabelText("Technical indicators")).toHaveValue("200");

    fireEvent.change(screen.getByLabelText("Paths"), { target: { value: "20.000" } });
    fireEvent.change(screen.getByLabelText("Band width k"), { target: { value: "1,25" } });
    fireEvent.click(saveButton());

    await saved();
    const {
      settings_version: _version,
      weight_shares: _shares,
      weight_share_total: _total,
      weight_total: _weightTotal,
      period_rule_labels: _labels,
      model_names: _names,
      ...body
    } = SETTINGS;
    void [_version, _shares, _total, _weightTotal, _labels, _names];
    expect(puts).toEqual([
      {
        ...body,
        // The weights go back as the form shows them (no trailing zeros).
        weights: {
          trend_channel: "33.34",
          monte_carlo: "0",
          record_high: "33.33",
          technical: "33.33",
        },
        parameters: { ...body.parameters, trend_channel_k: 1.25, monte_carlo_paths: 20000 },
      },
    ]);
  });

  it("reads thresholds typed with a plus sign or the true minus sign", async () => {
    const { puts } = renderSection();
    fireEvent.change(await screen.findByLabelText("Overpriced above"), {
      target: { value: "+40" },
    });
    fireEvent.change(screen.getByLabelText("Underpriced below"), { target: { value: "−20" } });

    fireEvent.click(saveButton());

    await saved();
    expect((puts[0] as Body).thresholds).toEqual({ lower: -20, upper: 40 });
  });

  it("draws the three-band gauge for the thresholds being typed", async () => {
    renderSection();
    fireEvent.change(await screen.findByLabelText("Underpriced below"), {
      target: { value: "-20" },
    });

    const ticks = [...card().querySelectorAll("[data-slot=thresholds-gauge] [data-tick]")];
    expect(ticks.map((t) => t.textContent)).toEqual(["−100", "−20", "+33", "+100"]);
  });

  it("shows the period rule as fixed rows from the API, one select each, and saves the choice", async () => {
    const { puts } = renderSection();
    const header = await screen.findByRole("columnheader", { name: "Sell window" });
    const table = header.closest("table") as HTMLTableElement;
    expect(
      within(table)
        .getAllByRole("row")
        .map((r) => (r as HTMLTableRowElement).cells[0]?.textContent),
    ).toEqual(["Sell window", "Up to 1 month", "Up to 6 months", "Longer than 6 months"]);
    expect(card()).not.toHaveTextContent("30,4375");

    choose(screen.getByRole("combobox", { name: "Period for windows up to 6 months" }), "5Y");
    choose(
      screen.getByRole("combobox", { name: "Period for windows longer than 6 months" }),
      "Max",
    );
    fireEvent.click(saveButton());

    await saved();
    expect((puts[0] as Body).period_rule).toEqual({
      steps: [
        { max_days: 30.4375, period: "1Y" },
        { max_days: 182.625, period: "5Y" },
      ],
      longer: "MAX",
    });
  });

  it("keeps the Default model select disabled under Consensus and saves the chosen model", async () => {
    const { puts } = renderSection();
    const select = await screen.findByRole("combobox", { name: "Default model" });
    expect(select).toBeDisabled();

    fireEvent.click(screen.getByRole("radio", { name: "Default model" }));
    expect(select).toBeEnabled();
    expect(screen.getByLabelText("Weight for Log-linear trend channel")).toBeVisible();
    choose(select, "Technical indicators");
    fireEvent.click(saveButton());

    await saved();
    expect((puts[0] as Body).default_model).toBe("technical");
  });

  it("refuses text that is not a number, says nothing was saved and calls no API", async () => {
    const { puts } = renderSection();
    fireEvent.change(await screen.findByLabelText("Overpriced above"), {
      target: { value: "abc" },
    });
    fireEvent.change(screen.getByLabelText("Paths"), { target: { value: "x" } });

    fireEvent.click(saveButton());

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Nothing was saved");
    expect(alert).toHaveTextContent("Fix the 2 fields below and save again.");
    expect(screen.getByLabelText("Overpriced above")).toBeInvalid();
    expect(screen.getByLabelText("Overpriced above")).toHaveAccessibleDescription(
      "Enter a number, like 1,5.",
    );
    expect(puts).toEqual([]);
  });

  it("clears a field's error when the field is edited", async () => {
    renderSection();
    fireEvent.change(await screen.findByLabelText("Underpriced below"), {
      target: { value: "abc" },
    });
    fireEvent.click(saveButton());
    await screen.findByRole("alert");

    fireEvent.change(screen.getByLabelText("Underpriced below"), { target: { value: "-30" } });

    expect(screen.getByLabelText("Underpriced below")).not.toBeInvalid();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("shows a 422 problem next to its field and counts it at the top", async () => {
    renderSection({
      put: () => problem([{ loc: ["body", "thresholds", "lower"], msg: "Too low" }]),
    });
    await screen.findByLabelText("Underpriced below");
    fireEvent.click(saveButton());

    expect(await screen.findByText("Too low")).toBeVisible();
    expect(screen.getByLabelText("Underpriced below")).toBeInvalid();
    expect(screen.getByRole("alert")).toHaveTextContent("Fix the field below and save again.");
    expect(screen.queryByText("Valuation settings are in effect.")).toBeNull();
  });

  it.each([
    [["body", "weights"], "Consensus weights: weights must not all be 0"],
    [["body", "thresholds"], "Label thresholds: lower must be below upper"],
    [["body", "period_rule"], "Suggested analysis period: steps must increase"],
    [["body"], "steps must increase"],
  ])("names the part of the document a whole-document error at %j is about", async (loc, text) => {
    const msg = text.includes(": ") ? text.split(": ")[1] : text;
    renderSection({ put: () => problem([{ loc, msg }]) });
    await screen.findByLabelText("Underpriced below");
    fireEvent.click(saveButton());

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Nothing was saved");
    expect(alert).toHaveTextContent(text);
  });

  it("refetches projections, suggested periods and labels after a save", async () => {
    const { router } = renderSection();
    const { queryClient } = router.options.context;
    const query = { window: 1, window_unit: "months" as const };
    await queryClient.fetchQuery(getSuggestedPeriodOptions({ query }));
    await queryClient.fetchQuery(listLabelsOptions());

    await screen.findByLabelText("Underpriced below");
    fireEvent.click(saveButton());
    await saved();

    expect(queryClient.getQueryState(getSuggestedPeriodQueryKey({ query }))?.isInvalidated).toBe(
      true,
    );
    expect(queryClient.getQueryState(listLabelsOptions().queryKey)?.isInvalidated).toBe(true);
  });

  it("confirms a save with the Settings saved toast", async () => {
    renderSection();
    await screen.findByLabelText("Underpriced below");
    fireEvent.click(saveButton());

    // sonner mounts a toast hidden and reveals it on the next frame; wait for that, not just the text.
    await waitFor(() => expect(screen.getByText("Settings saved")).toBeVisible());
    expect(await saved()).toBeVisible();
  });

  it("resets to the defaults from the API and shows them", async () => {
    const { resets } = renderSection();
    fireEvent.change(await screen.findByLabelText("Paths"), { target: { value: "12.000" } });

    fireEvent.click(screen.getByRole("button", { name: "Reset to defaults" }));

    await saved();
    expect(resets).toHaveLength(1);
    expect(screen.getByLabelText("Paths")).toHaveValue("10.000");
    expect(screen.getByLabelText("Weight for Monte Carlo (GBM)")).toHaveValue("25");
  });

  it("is busy while the settings load", () => {
    renderSection({ get: () => new Promise<Response>(() => {}) });

    return screen.findByRole("region", { name: "Valuation" }).then((region) => {
      expect(region).toHaveAttribute("aria-busy", "true");
      expect(screen.queryByRole("button", { name: "Save valuation settings" })).toBeNull();
    });
  });

  it("says so when the settings cannot be loaded", async () => {
    renderSection({
      get: () => json({ title: "Error", status: 500 }, 500, "application/problem+json"),
    });

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Could not load the Valuation settings.",
    );
  });
});
