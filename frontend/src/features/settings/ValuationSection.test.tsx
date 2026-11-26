import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen } from "@testing-library/react";
import { vi } from "vitest";
import {
  getSuggestedPeriodOptions,
  getSuggestedPeriodQueryKey,
} from "@/api/generated/@tanstack/react-query.gen";
import { App } from "@/App";
import { createAppRouter } from "@/router";

const json = (body: unknown, status = 200, type = "application/json") =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": type } });

const SETTINGS = {
  settings_version: 3,
  default_model: null,
  weights: { trend_channel: 1, monte_carlo: 0, record_high: 1, technical: 1 },
  thresholds: { lower: -33, upper: 33.5 },
  parameters: {
    trend_channel_k: 2,
    monte_carlo_paths: 10000,
    technical: {
      bollinger_length: 20,
      bollinger_width: 2,
      rsi_length: 14,
      moving_average_length: 50,
    },
  },
  period_rule: {
    steps: [
      { max_days: 31, period: "1Y" },
      { max_days: 183, period: "3Y" },
    ],
    longer: "MAX",
  },
  min_points: { trend_channel: 30, monte_carlo: 30, record_high: 30, technical: 60 },
};

function renderSection(put: (body: unknown) => Response = () => json(SETTINGS)) {
  const puts: unknown[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const key = `${request.method} ${new URL(request.url).pathname}`;
      if (key === "GET /api/v1/auth/session") return json({ identifier: "owner@example.com" });
      if (key === "GET /api/v1/system/status") return json({ status: "ok" });
      if (key === "GET /api/v1/valuation/settings") return json(SETTINGS);
      if (key === "GET /api/v1/valuation/suggested-period") {
        return json({ period: "1Y" });
      }
      if (key === "PUT /api/v1/valuation/settings") {
        const body: unknown = await request.json();
        puts.push(body);
        return put(body);
      }
      throw new Error(`unexpected request ${key}`);
    }),
  );
  const router = createAppRouter(
    createMemoryHistory({ initialEntries: ["/settings?section=valuation"] }),
  );
  render(<App router={router} />);
  return { puts, router };
}

describe("Valuation settings section", () => {
  it("loads the stored settings with decimal commas and saves the full document", async () => {
    const { puts } = renderSection();

    expect(await screen.findByLabelText("Upper threshold")).toHaveValue("33,5");
    expect(screen.getByLabelText("Lower threshold")).toHaveValue("-33");
    expect(screen.getByLabelText("Weight Trend channel")).toHaveValue("1");
    expect(screen.getByLabelText("Minimum data points Technical")).toHaveValue("60");

    fireEvent.change(screen.getByLabelText("Upper threshold"), { target: { value: "40,5" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText("Settings saved")).toBeVisible();
    expect(puts).toEqual([{ ...SETTINGS_BODY(), thresholds: { lower: -33, upper: 40.5 } }]);
  });

  it("notes that Monte Carlo has targets only", async () => {
    renderSection();
    expect(await screen.findByText(/targets only, weight 0 in the score/i)).toBeVisible();
  });

  it("swaps weights for a model select on Default model", async () => {
    const { puts } = renderSection();
    await screen.findByLabelText("Weight Trend channel");

    fireEvent.click(screen.getByRole("radio", { name: "Default model" }));

    expect(screen.queryByLabelText("Weight Trend channel")).toBeNull();
    fireEvent.change(screen.getByLabelText("Model"), { target: { value: "technical" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await screen.findByText("Settings saved");
    expect((puts[0] as { default_model: string }).default_model).toBe("technical");
  });

  it("shows a 422 problem next to its field", async () => {
    renderSection(() =>
      json(
        {
          type: "about:blank",
          title: "Unprocessable",
          status: 422,
          detail: "invalid",
          instance: "/api/v1/valuation/settings",
          errors: [
            {
              loc: ["body", "thresholds", "lower"],
              msg: "Lower must be between -100 and 0",
              type: "value_error",
            },
          ],
        },
        422,
        "application/problem+json",
      ),
    );
    await screen.findByLabelText("Lower threshold");
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText("Lower must be between -100 and 0")).toBeVisible();
    expect(screen.getByLabelText("Lower threshold")).toBeInvalid();
    expect(screen.queryByText("Settings saved")).toBeNull();
  });

  it("refuses text that is not a number without calling the API", async () => {
    const { puts } = renderSection();
    fireEvent.change(await screen.findByLabelText("Lower threshold"), { target: { value: "abc" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText("Enter a number such as 2,5")).toBeVisible();
    expect(puts).toEqual([]);
  });

  it("invalidates cached projection and suggested-period queries after a save", async () => {
    const { router } = renderSection();
    const { queryClient } = router.options.context;
    const periodKey = getSuggestedPeriodQueryKey({ query: { window: 1, window_unit: "months" } });
    await queryClient.fetchQuery(
      getSuggestedPeriodOptions({ query: { window: 1, window_unit: "months" } }),
    );
    expect(queryClient.getQueryState(periodKey)?.isInvalidated).toBe(false);

    await screen.findByLabelText("Lower threshold");
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await screen.findByText("Settings saved");

    expect(queryClient.getQueryState(periodKey)?.isInvalidated).toBe(true);
  });
});

function SETTINGS_BODY() {
  const { settings_version: _version, ...body } = SETTINGS;
  void _version;
  return body;
}
