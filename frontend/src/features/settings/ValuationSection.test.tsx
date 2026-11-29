import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen } from "@testing-library/react";
import { vi } from "vitest";
import {
  getSuggestedPeriodOptions,
  listLabelsOptions,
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
  thresholds: { lower: -33, upper: 33 },
  parameters: {
    trend_channel_k: 2,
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
      { max_days: 31, period: "1Y" },
      { max_days: 183, period: "3Y" },
    ],
    longer: "MAX",
  },
  min_points: { trend_channel: 30, monte_carlo: 30, record_high: 30, technical: 60 },
};

function renderSection(
  put: (body: unknown) => Response = () => json(SETTINGS),
  stored: typeof SETTINGS = SETTINGS,
) {
  const puts: unknown[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const key = `${request.method} ${new URL(request.url).pathname}`;
      if (key === "GET /api/v1/auth/session") return json({ identifier: "owner@example.com" });
      if (key === "GET /api/v1/system/status") return json({ status: "ok" });
      if (key === "GET /api/v1/valuation/settings") return json(stored);
      if (key === "GET /api/v1/valuation/labels") return json({ items: [], next_cursor: null });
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

    expect(await screen.findByLabelText("Bollinger width")).toHaveValue("2,5");
    expect(screen.getByLabelText("Upper threshold")).toHaveValue("33");
    expect(screen.getByLabelText("Lower threshold")).toHaveValue("-33");
    expect(screen.getByLabelText("Weight Trend channel")).toHaveValue("1");
    expect(screen.getByLabelText("Minimum data points Technical")).toHaveValue("60");

    fireEvent.change(screen.getByLabelText("Bollinger width"), { target: { value: "3,5" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText("Settings saved")).toBeVisible();
    const body = SETTINGS_BODY();
    expect(puts).toEqual([
      {
        ...body,
        parameters: {
          ...body.parameters,
          technical: { ...body.parameters.technical, bollinger_width: 3.5 },
        },
      },
    ]);
  });

  it("reads a Dutch decimal comma in a plain input: 1,25 saves 1.25", async () => {
    const { puts } = renderSection();
    fireEvent.change(await screen.findByLabelText("Trend channel k"), {
      target: { value: "1,25" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findByText("Settings saved")).toBeVisible();
    expect(puts).toEqual([
      expect.objectContaining({
        parameters: expect.objectContaining({ trend_channel_k: 1.25 }),
      }),
    ]);
  });

  it("reads a Dutch thousands point: 20.000 paths saves 20000", async () => {
    const { puts } = renderSection();
    fireEvent.change(await screen.findByLabelText("Monte Carlo paths"), {
      target: { value: "20.000" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findByText("Settings saved")).toBeVisible();
    expect(puts).toEqual([
      expect.objectContaining({
        parameters: expect.objectContaining({ monte_carlo_paths: 20000 }),
      }),
    ]);
  });

  it("keeps the stored Monte Carlo weight when saving", async () => {
    const stored = { ...SETTINGS, weights: { ...SETTINGS.weights, monte_carlo: 25 } };
    const { puts } = renderSection(() => json(stored), stored);
    await screen.findByLabelText("Weight Monte Carlo");

    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await screen.findByText("Settings saved");
    expect((puts[0] as { weights: { monte_carlo: number } }).weights.monte_carlo).toBe(25);
  });

  it("adds and removes suggested-period steps", async () => {
    const { puts } = renderSection();
    await screen.findByLabelText("Window up to (days) 2");

    fireEvent.click(screen.getByRole("button", { name: "Add period step" }));
    fireEvent.change(screen.getByLabelText("Window up to (days) 3"), { target: { value: "730" } });
    fireEvent.change(screen.getByLabelText("Period 3"), { target: { value: "5Y" } });
    fireEvent.click(screen.getByRole("button", { name: "Remove period step 1" }));
    expect(screen.queryByLabelText("Window up to (days) 3")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await screen.findByText("Settings saved");
    expect((puts[0] as { period_rule: unknown }).period_rule).toEqual({
      steps: [
        { max_days: 183, period: "3Y" },
        { max_days: 730, period: "5Y" },
      ],
      longer: "MAX",
    });
  });

  it("clears a field's error when the field is edited", async () => {
    renderSection();
    fireEvent.change(await screen.findByLabelText("Lower threshold"), { target: { value: "abc" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findByText("Enter a number such as 2,5")).toBeVisible();

    fireEvent.change(screen.getByLabelText("Lower threshold"), { target: { value: "-30" } });

    expect(screen.queryByText("Enter a number such as 2,5")).toBeNull();
    expect(screen.getByLabelText("Lower threshold")).not.toBeInvalid();
  });

  it("clears a 422 field error when the field is edited", async () => {
    renderSection(() =>
      json(
        {
          type: "about:blank",
          title: "Unprocessable",
          status: 422,
          detail: "invalid",
          instance: "/api/v1/valuation/settings",
          errors: [{ loc: ["body", "thresholds", "lower"], msg: "Too low", type: "value_error" }],
        },
        422,
        "application/problem+json",
      ),
    );
    await screen.findByLabelText("Lower threshold");
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findByText("Too low")).toBeVisible();

    fireEvent.change(screen.getByLabelText("Lower threshold"), { target: { value: "-30" } });

    expect(screen.queryByText("Too low")).toBeNull();
  });

  it("shows a whole-document 422 message without a field prefix", async () => {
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
              loc: ["body"],
              msg: "period suggestion steps must be positive, strictly increasing",
              type: "value_error",
            },
          ],
        },
        422,
        "application/problem+json",
      ),
    );
    fireEvent.click(await screen.findByRole("button", { name: "Add period step" }));
    fireEvent.change(screen.getByLabelText("Window up to (days) 3"), { target: { value: "10" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(
      /^period suggestion steps must be positive, strictly increasing$/,
    );
  });

  it.each([
    [["body", "weights"], "Weights: weights must add up to 100"],
    [["body", "thresholds"], "Thresholds: lower must be below upper"],
    [["body", "period_rule"], "Suggested period: steps must increase"],
    [["body", "min_points", "technical"], "Minimum data points Technical: too few"],
  ])("labels the whole-document error at %j", async (loc, expected) => {
    const msg = expected.split(": ")[1];
    renderSection(() =>
      json(
        {
          type: "about:blank",
          title: "Unprocessable",
          status: 422,
          detail: "invalid",
          instance: "/api/v1/valuation/settings",
          errors: [{ loc, msg, type: "value_error" }],
        },
        422,
        "application/problem+json",
      ),
    );
    await screen.findByLabelText("Lower threshold");
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    await screen.findByText(new RegExp(msg));
    const text = document.body.textContent ?? "";
    expect(text).not.toMatch(/period rule|min points|period_rule|min_points/);
    if (loc[1] !== "min_points") {
      expect(await screen.findByRole("alert")).toHaveTextContent(expected);
    }
  });

  it("invalidates the cached labels after a save", async () => {
    const { router } = renderSection();
    const { queryClient } = router.options.context;
    await queryClient.fetchQuery(listLabelsOptions());
    const key = listLabelsOptions().queryKey;
    expect(queryClient.getQueryState(key)?.isInvalidated).toBe(false);

    await screen.findByLabelText("Lower threshold");
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await screen.findByText("Settings saved");

    expect(queryClient.getQueryState(key)?.isInvalidated).toBe(true);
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
