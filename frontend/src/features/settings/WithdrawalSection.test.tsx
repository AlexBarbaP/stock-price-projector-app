import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { vi } from "vitest";
import type { NextYearPreviewResponse, WithdrawalSettingsResponse } from "@/api/generated";
import { getNextYearPreviewOptions } from "@/api/generated/@tanstack/react-query.gen";
import { App } from "@/App";
import { createAppRouter } from "@/router";

const json = (body: unknown, status = 200, type = "application/json") =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": type } });

const SETTINGS: WithdrawalSettingsResponse = {
  scaling: { overpriced: "1.50", on_price: "0.75", underpriced: "0.00" },
  effects: {
    overpriced: { kind: "more", percent: 50 },
    on_price: { kind: "less", percent: 25 },
    underpriced: { kind: "never", percent: 100 },
  },
};
const SAVED: WithdrawalSettingsResponse = {
  scaling: { overpriced: "2.00", on_price: "0.75", underpriced: "0.00" },
  effects: { ...SETTINGS.effects, overpriced: { kind: "more", percent: 100 } },
};
const YEAR_BODY = {
  year: 2026,
  target: "24000.00",
  previous_target: "20000.00",
  dividends_count: true,
};

type Handlers = {
  years?: Record<number, Record<string, unknown>>;
  settings?: WithdrawalSettingsResponse;
  putYear?: (body: unknown) => Response;
  putSettings?: (body: unknown) => Response;
};

function renderSection(h: Handlers = {}) {
  const years: Record<number, Record<string, unknown>> = h.years ?? {
    2026: YEAR_BODY,
    2027: { year: 2027, target: null, previous_target: "24000.00", dividends_count: true },
  };
  const calls: { key: string; body: unknown }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const key = `${request.method} ${new URL(request.url).pathname}`;
      const year = /\/withdrawal\/years\/(\d+)$/.exec(key)?.[1];
      if (key === "GET /api/v1/auth/session") return json({ identifier: "owner@example.com" });
      if (key === "GET /api/v1/system/status") return json({ status: "ok" });
      if (key === "GET /api/v1/withdrawal/years")
        return json({ current: 2026, years: [2026, 2027] });
      if (year && request.method === "GET") return json(years[Number(year)]);
      if (key === "GET /api/v1/withdrawal/settings") return json(h.settings ?? SETTINGS);
      if (year && request.method === "PUT") {
        const body: unknown = await request.json();
        calls.push({ key, body });
        return (h.putYear ?? (() => json(years[Number(year)])))(body);
      }
      if (key === "PUT /api/v1/withdrawal/settings") {
        const body: unknown = await request.json();
        calls.push({ key, body });
        return (h.putSettings ?? (() => json(SAVED)))(body);
      }
      if (key === "POST /api/v1/withdrawal/settings/reset") {
        calls.push({ key, body: null });
        return json(SETTINGS);
      }
      throw new Error(`unexpected request ${key}`);
    }),
  );
  const router = createAppRouter(
    createMemoryHistory({ initialEntries: ["/settings?section=withdrawal"] }),
  );
  render(<App router={router} />);
  return { calls, queryClient: router.options.context.queryClient };
}

const noTargetPreview: NextYearPreviewResponse = {
  year: 2027,
  status: "no-target",
  target: null,
  target_year: null,
  months: [],
  total: "0.00",
};

const target = () => screen.findByLabelText("Yearly target");
const save = () =>
  fireEvent.click(screen.getByRole("button", { name: "Save withdrawal settings" }));
const saved = () => screen.findByText("Withdrawal settings are in effect.");

describe("Withdrawal settings section", () => {
  it("is one card with the design's title, description, fieldsets and one save", async () => {
    renderSection();
    await target();

    const card = screen.getByRole("region", { name: "Withdrawal" });
    expect(
      within(card).getByText(
        "What you want to withdraw this year and how the plan reacts to valuation. The plan recalculates when you save.",
      ),
    ).toBeVisible();
    expect(within(card).getByRole("group", { name: "Yearly target" })).toBeVisible();
    expect(within(card).getByRole("group", { name: "Valuation scaling" })).toBeVisible();
    expect(within(card).getAllByRole("button", { name: /^Save/ })).toHaveLength(1);
    expect(within(card).getByRole("button", { name: "Reset scaling to defaults" })).toBeVisible();
  });

  it("shows the year select, the target with a € prefix and grouping, and the dividends switch", async () => {
    renderSection();

    expect(await target()).toHaveValue("24.000,00");
    expect(screen.getByLabelText("Yearly target")).toHaveAccessibleDescription(
      /A soft target: a shortfall is allowed and not carried over\./,
    );
    expect(screen.getByRole("combobox", { name: "Year" })).toHaveTextContent("2026");
    const dividends = screen.getByRole("switch", { name: "Dividends count toward the target" });
    expect(dividends).toBeChecked();
    expect(screen.getByText("On")).toBeVisible();
  });

  it("shows the scaling table with label badges, × multipliers with two decimals and the API's effects", async () => {
    renderSection();
    await target();

    const rows = within(screen.getByRole("columnheader", { name: "Effect" }).closest("table")!)
      .getAllByRole("row")
      .slice(1);
    expect(rows.map((r) => (r as HTMLTableRowElement).cells[0]?.textContent)).toEqual([
      "Overpriced",
      "On price",
      "Underpriced",
    ]);
    expect(rows.map((r) => (r as HTMLTableRowElement).cells[2]?.textContent)).toEqual([
      "Sell 50% more than the base amount",
      "Sell 25% less than the base amount",
      "Never sell underpriced ETFs (fixed)",
    ]);
    expect(screen.getByLabelText("Multiplier when overpriced")).toHaveValue("1,50");
    expect(screen.getByLabelText("Multiplier when on price")).toHaveValue("0,75");
    const underpriced = screen.getByLabelText("Multiplier when underpriced");
    expect(underpriced).toHaveValue("0,00");
    expect(underpriced).toBeDisabled();
    expect(within(rows[0]!).getByText("×")).toBeVisible();
  });

  it("keeps an underpriced multiplier stored above 0 editable", async () => {
    renderSection({
      settings: {
        scaling: { ...SETTINGS.scaling, underpriced: "0.50" },
        effects: { ...SETTINGS.effects, underpriced: { kind: "less", percent: 50 } },
      },
    });
    await target();

    expect(screen.getByLabelText("Multiplier when underpriced")).toBeEnabled();
    expect(screen.getByText("Sell 50% less than the base amount")).toBeVisible();
  });

  it("saves the target and the multipliers with one button", async () => {
    const { calls } = renderSection();
    fireEvent.change(await target(), { target: { value: "13.500,5" } });
    fireEvent.click(screen.getByRole("switch", { name: "Dividends count toward the target" }));
    fireEvent.change(screen.getByLabelText("Multiplier when overpriced"), {
      target: { value: "2" },
    });
    save();

    await saved();
    expect(calls).toEqual([
      {
        key: "PUT /api/v1/withdrawal/years/2026",
        body: { target: "13500.5", dividends_count: false },
      },
      {
        key: "PUT /api/v1/withdrawal/settings",
        body: { scaling: { overpriced: "2", on_price: "0.75", underpriced: "0.00" } },
      },
    ]);
    expect(screen.getByLabelText("Multiplier when overpriced")).toHaveValue("2,00");
    expect(screen.getByText("Sell 100% more than the base amount")).toBeVisible();
  });

  it("refreshes the next-year preview after a save, so it never shows the old target", async () => {
    const { queryClient } = renderSection();
    const key = getNextYearPreviewOptions().queryKey;
    queryClient.setQueryData(key, noTargetPreview);
    fireEvent.change(await target(), { target: { value: "13.500,5" } });
    save();

    await saved();
    expect(queryClient.getQueryState(key)?.isInvalidated).toBe(true);
  });

  it("only sends the part that changed", async () => {
    const { calls } = renderSection();
    fireEvent.change(await screen.findByLabelText("Multiplier when on price"), {
      target: { value: "1" },
    });
    save();

    await saved();
    expect(calls.map((c) => c.key)).toEqual(["PUT /api/v1/withdrawal/settings"]);
  });

  it("says the effect applies on save while a multiplier is edited", async () => {
    renderSection();
    fireEvent.change(await screen.findByLabelText("Multiplier when overpriced"), {
      target: { value: "2" },
    });

    expect(screen.getByText("Applies when you save.")).toBeVisible();
  });

  it("loads the other selectable year and saves its prefilled target", async () => {
    const { calls } = renderSection();
    await target();

    fireEvent.keyDown(screen.getByRole("combobox", { name: "Year" }), { key: "Enter" });
    fireEvent.click(screen.getByRole("option", { name: "2027" }));

    expect(await screen.findByText(/Prefilled from last year's target/)).toBeVisible();
    expect(screen.getByLabelText("Yearly target")).toHaveValue("24.000,00");
    save();
    await saved();
    expect(calls).toEqual([
      {
        key: "PUT /api/v1/withdrawal/years/2027",
        body: { target: "24000.00", dividends_count: true },
      },
    ]);
  });

  it("refuses a negative target and a multiplier that is not a number, saving nothing", async () => {
    const { calls } = renderSection();
    fireEvent.change(await target(), { target: { value: "-2.400,00" } });
    fireEvent.change(screen.getByLabelText("Multiplier when overpriced"), {
      target: { value: "1,5x" },
    });
    save();

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("Nothing was saved");
    expect(alert).toHaveTextContent("Fix the 2 fields below and save again.");
    expect(screen.getByLabelText("Yearly target")).toHaveAccessibleDescription(
      /Enter € 0,00 or more\./,
    );
    expect(screen.queryByText(/A soft target/)).toBeNull();
    expect(screen.getByLabelText("Multiplier when overpriced")).toHaveAccessibleDescription(
      /Enter a number, like 1,5\./,
    );
    expect(screen.getByText("Sell more than the base amount")).toBeVisible();
    expect(calls).toEqual([]);
  });

  it("shows an API validation error beside its multiplier", async () => {
    renderSection({
      putSettings: () =>
        json(
          {
            type: "about:blank",
            title: "Validation failed",
            status: 422,
            errors: [{ loc: ["body", "scaling", "on_price"], msg: "Must be 3 or less" }],
          },
          422,
          "application/problem+json",
        ),
    });
    fireEvent.change(await screen.findByLabelText("Multiplier when on price"), {
      target: { value: "9" },
    });
    save();

    expect(await screen.findByText("Must be 3 or less")).toBeVisible();
    expect(screen.getByLabelText("Multiplier when on price")).toBeInvalid();
    expect(screen.getByRole("alert")).toHaveTextContent("Fix the field below and save again.");
    expect(screen.queryByText("Withdrawal settings are in effect.")).toBeNull();
  });

  it("says the scaling was saved when only the yearly target was refused", async () => {
    renderSection({
      putYear: () =>
        json(
          {
            type: "about:blank",
            title: "Validation failed",
            status: 422,
            errors: [{ loc: ["body", "target"], msg: "Too large" }],
          },
          422,
          "application/problem+json",
        ),
    });
    fireEvent.change(await target(), { target: { value: "99.000" } });
    fireEvent.change(screen.getByLabelText("Multiplier when overpriced"), {
      target: { value: "2" },
    });
    save();

    expect(await screen.findByText("Too large")).toBeVisible();
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("Not everything was saved");
    expect(alert).toHaveTextContent(
      "The valuation scaling was saved; the yearly target was not. Fix the field below and save again.",
    );
    expect(screen.queryByText("Withdrawal settings are in effect.")).toBeNull();
  });

  it("says the yearly target was saved when only the scaling was refused", async () => {
    renderSection({
      putSettings: () =>
        json(
          {
            type: "about:blank",
            title: "Validation failed",
            status: 422,
            errors: [{ loc: ["body", "scaling", "on_price"], msg: "Must be 3 or less" }],
          },
          422,
          "application/problem+json",
        ),
    });
    fireEvent.change(await target(), { target: { value: "25.000" } });
    fireEvent.change(screen.getByLabelText("Multiplier when on price"), {
      target: { value: "9" },
    });
    save();

    expect(await screen.findByText("Must be 3 or less")).toBeVisible();
    expect(screen.getByRole("alert")).toHaveTextContent(
      "The yearly target was saved; the valuation scaling was not.",
    );
  });

  it("resets the scaling to the defaults from the API", async () => {
    const { calls } = renderSection();
    fireEvent.change(await screen.findByLabelText("Multiplier when overpriced"), {
      target: { value: "2" },
    });

    fireEvent.click(screen.getByRole("button", { name: "Reset scaling to defaults" }));

    await saved();
    expect(calls.map((c) => c.key)).toEqual(["POST /api/v1/withdrawal/settings/reset"]);
    expect(screen.getByLabelText("Multiplier when overpriced")).toHaveValue("1,50");
  });
});
