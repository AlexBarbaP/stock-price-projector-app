import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

// Eleven months at 2.000,01 and a December that takes the leftover cents: the API's figures, which
// the screen must show as they come (a sum or a division here would not give these).
const months = Array.from({ length: 12 }, (_, i) => ({
  month: `2027-${String(i + 1).padStart(2, "0")}`,
  amount: i === 11 ? "1999.89" : "2000.01",
}));

const preview = (over: Record<string, unknown> = {}) => ({
  year: 2027,
  status: "ok",
  target: "24000.00",
  target_year: 2027,
  months,
  total: "24000.00",
  ...over,
});

const noTargetPlan = { status: "no-target", year: 2026 };

let requests: string[] = [];

function stubApi(
  next: unknown = preview(),
  thisYear: unknown = noTargetPlan,
  yearsBody: unknown = { current: 2026, years: [2026, 2027] },
) {
  requests = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const key = `${request.method} ${new URL(request.url).pathname}`;
      requests.push(key);
      if (key === "GET /api/v1/auth/registration") return json({ open: false });
      if (key === "GET /api/v1/auth/session") return json({ identifier: "owner@example.com" });
      if (key === "GET /api/v1/notifications/unread-count") return json({ count: 0 });
      if (key === "GET /api/v1/system/status") return json({ status: "ok", database: "ready" });
      if (key === "GET /api/v1/withdrawal/years") return json(yearsBody);
      if (key === "GET /api/v1/withdrawal/plan") return json(thisYear);
      if (key === "GET /api/v1/withdrawal/plan/next-year") {
        if (next === "fail") return json({ title: "boom" }, 500);
        return json(next);
      }
      throw new Error(`unexpected request ${key}`);
    }),
  );
}

function renderPlan(entry = "/withdrawal-plan") {
  const router = createAppRouter(createMemoryHistory({ initialEntries: [entry] }));
  return render(<App router={router} />);
}

const flat = (el: HTMLElement) => (el.textContent ?? "").replaceAll(" ", " ");
const ADVICE = "Estimates based on historical prices, not investment advice.";

describe("Year switcher", () => {
  it("shows the years from the API with this year selected and next year not fetched", async () => {
    stubApi();
    renderPlan();

    const group = await screen.findByRole("radiogroup", { name: "Plan year" });
    const [thisYear, nextYear] = within(group).getAllByRole("radio");
    expect(thisYear).toHaveTextContent("2026");
    expect(nextYear).toHaveTextContent("2027");
    expect(thisYear).toBeChecked();
    expect(await screen.findByText("Set a yearly withdrawal target to get a plan")).toBeVisible();
    expect(requests).not.toContain("GET /api/v1/withdrawal/plan/next-year");
  });

  it("takes the years from the API, not from the browser clock", async () => {
    // The real clock is not in 2031; only the response says so.
    stubApi(preview({ year: 2032 }), noTargetPlan, { current: 2031, years: [2031, 2032] });
    renderPlan();

    const group = await screen.findByRole("radiogroup", { name: "Plan year" });
    const [thisYear, nextYear] = within(group).getAllByRole("radio");
    expect(thisYear).toHaveTextContent("2031");
    expect(nextYear).toHaveTextContent("2032");
  });

  it("labels the next-year tab with the year the preview card shows, once it has loaded", async () => {
    // Across Amsterdam midnight on 31 December the years response can lag the preview.
    stubApi(preview({ year: 2028 }), noTargetPlan, { current: 2026, years: [2026, 2027] });
    renderPlan("/withdrawal-plan?view=next-year");

    expect(await screen.findByRole("table", { name: "Next-year preview for 2028" })).toBeVisible();
    const group = screen.getByRole("radiogroup", { name: "Plan year" });
    const [, nextYear] = within(group).getAllByRole("radio");
    expect(nextYear).toHaveTextContent("2028");
    expect(nextYear).toBeChecked();
  });

  it("shows the year line under the title on the next-year tab, as on this year's", async () => {
    stubApi();
    renderPlan("/withdrawal-plan?view=next-year");

    await screen.findByRole("table", { name: /Next-year preview/ });
    expect(screen.getByText("2027 · monthly preview")).toBeVisible();
  });

  it("opens the next-year tab on view=next-year, without loading this year's plan", async () => {
    stubApi();
    renderPlan("/withdrawal-plan?view=next-year");

    expect(await screen.findByRole("table", { name: /Next-year preview/ })).toBeVisible();
    expect(screen.getByRole("radio", { name: "2027" })).toBeChecked();
    expect(requests).not.toContain("GET /api/v1/withdrawal/plan");
  });

  it("switches to next year and back, keeping the choice in the address", async () => {
    stubApi();
    renderPlan();

    fireEvent.click(await screen.findByRole("radio", { name: "2027" }));
    expect(await screen.findByRole("table", { name: /Next-year preview/ })).toBeVisible();
    expect(screen.getByRole("radio", { name: "2027" })).toBeChecked();
    fireEvent.click(screen.getByRole("radio", { name: "2026" }));
    expect(await screen.findByText("Set a yearly withdrawal target to get a plan")).toBeVisible();
    expect(screen.queryByRole("table", { name: /Next-year preview/ })).toBeNull();
  });
});

describe("Next-year preview", () => {
  it("shows twelve months, the target and the total verbatim, the settings link and the note", async () => {
    stubApi();
    renderPlan("/withdrawal-plan?view=next-year");

    const table = await screen.findByRole("table", { name: /Next-year preview/ });
    const rows = within(table).getAllByRole("row");
    // header + twelve months + total
    expect(rows).toHaveLength(14);
    expect(flat(rows[1])).toContain("January");
    expect(flat(rows[1])).toContain("€ 2.000,01");
    expect(flat(rows[12])).toContain("December");
    expect(flat(rows[12])).toContain("€ 1.999,89");
    expect(flat(rows[13])).toContain("Total");
    expect(flat(rows[13])).toContain("€ 24.000,00");
    expect(flat(screen.getByTestId("preview-target"))).toContain("€ 24.000,00");
    expect(
      screen.getByRole("link", { name: /Edit target in Withdrawal settings/ }),
    ).toHaveAttribute("href", "/settings?section=withdrawal");
    expect(
      screen.getByText(/From 1 January each month's real amount follows the valuation at the time/),
    ).toBeVisible();
    // No ETFs, shares or limit prices.
    expect(screen.queryByText(/limit price|shares/i)).toBeNull();
    expect(screen.queryByRole("button", { name: /Record sale/ })).toBeNull();
  });

  it("shows the API's total even when it is not the sum of the months", async () => {
    stubApi(preview({ total: "123.45" }));
    renderPlan("/withdrawal-plan?view=next-year");

    const table = await screen.findByRole("table", { name: /Next-year preview/ });
    const rows = within(table).getAllByRole("row");
    expect(flat(rows[13])).toContain("€ 123,45");
  });

  it("labels a target taken from this year, with the years from the response", async () => {
    stubApi(preview({ status: "prefilled", target_year: 2026 }));
    renderPlan("/withdrawal-plan?view=next-year");

    expect(
      await screen.findByText("Using 2026's target — no target set for 2027 yet"),
    ).toBeVisible();
    expect(screen.getByRole("link", { name: "Set 2027 target" })).toHaveAttribute(
      "href",
      "/settings?section=withdrawal",
    );
  });

  it("shows no prefilled label when the year has its own target", async () => {
    stubApi();
    renderPlan("/withdrawal-plan?view=next-year");
    await screen.findByRole("table", { name: /Next-year preview/ });
    expect(screen.queryByText(/no target set for/)).toBeNull();
  });

  it("shows the empty state with a settings link when neither year has a target", async () => {
    stubApi(
      preview({ status: "no-target", target: null, target_year: null, months: [], total: "0.00" }),
    );
    renderPlan("/withdrawal-plan?view=next-year");

    expect(await screen.findByText("Set a yearly withdrawal target to see 2027")).toBeVisible();
    expect(screen.getByRole("link", { name: "Set yearly target" })).toHaveAttribute(
      "href",
      "/settings?section=withdrawal",
    );
    expect(screen.queryByRole("table", { name: /Next-year preview/ })).toBeNull();
  });

  it("shows an error when the preview cannot load", async () => {
    stubApi("fail");
    renderPlan("/withdrawal-plan?view=next-year");
    expect(await screen.findByText("Could not load the next-year preview.")).toBeVisible();
  });

  it("shows the advice notice (F35)", async () => {
    stubApi();
    renderPlan("/withdrawal-plan?view=next-year");
    await screen.findByRole("table", { name: /Next-year preview/ });
    expect(screen.getByRole("note")).toHaveTextContent(ADVICE);
  });
});
