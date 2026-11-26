import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";

const json = (body: unknown, status = 200, type = "application/json") =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": type } });

const YEAR = new Date().getFullYear();
const SCALING = { overpriced: "1.50", on_price: "0.75", underpriced: "0.00" };

type Handlers = {
  year?: Record<string, unknown>;
  planFails?: boolean;
  putYear?: (body: unknown) => Response;
  putSettings?: (body: unknown) => Response;
};

function renderSection(h: Handlers = {}) {
  const yearBody = h.year ?? {
    year: YEAR,
    target: "12000.00",
    previous_target: "10000.00",
    dividends_count: true,
  };
  const calls: { key: string; body: unknown }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const key = `${request.method} ${new URL(request.url).pathname}`;
      if (key === "GET /api/v1/auth/session") return json({ identifier: "owner@example.com" });
      if (key === "GET /api/v1/system/status") return json({ status: "ok" });
      if (key === "GET /api/v1/withdrawal/plan" && h.planFails) {
        return json({ title: "Server error", status: 500 }, 500, "application/problem+json");
      }
      if (key === "GET /api/v1/withdrawal/plan") return json({ year: YEAR, status: "no-target" });
      if (key === `GET /api/v1/withdrawal/years/${YEAR}`) return json(yearBody);
      if (key === "GET /api/v1/withdrawal/settings") return json({ scaling: SCALING });
      if (key === `PUT /api/v1/withdrawal/years/${YEAR}`) {
        const body: unknown = await request.json();
        calls.push({ key, body });
        return (h.putYear ?? (() => json(yearBody)))(body);
      }
      if (key === "PUT /api/v1/withdrawal/settings") {
        const body: unknown = await request.json();
        calls.push({ key, body });
        return (h.putSettings ?? (() => json({ scaling: SCALING })))(body);
      }
      throw new Error(`unexpected request ${key}`);
    }),
  );
  const router = createAppRouter(
    createMemoryHistory({ initialEntries: ["/settings?section=withdrawal"] }),
  );
  render(<App router={router} />);
  return { calls };
}

describe("Withdrawal settings section", () => {
  it("loads the target and multipliers with decimal commas and saves the target", async () => {
    const { calls } = renderSection();

    expect(await screen.findByLabelText("Yearly target (€)")).toHaveValue("12000,00");
    expect(screen.getByLabelText("Dividends count toward the target")).toBeChecked();
    expect(await screen.findByLabelText("Overpriced multiplier")).toHaveValue("1,50");
    expect(screen.getByLabelText("On price multiplier")).toHaveValue("0,75");
    expect(screen.getByLabelText("Underpriced multiplier")).toHaveValue("0,00");

    fireEvent.change(screen.getByLabelText("Yearly target (€)"), { target: { value: "13500,5" } });
    fireEvent.click(screen.getByLabelText("Dividends count toward the target"));
    fireEvent.click(screen.getByRole("button", { name: "Save target" }));

    expect(await screen.findByText("Settings saved")).toBeInTheDocument();
    expect(calls).toEqual([
      {
        key: `PUT /api/v1/withdrawal/years/${YEAR}`,
        body: { target: "13500.5", dividends_count: false },
      },
    ]);
  });

  it("still shows the forms for this year when the plan cannot be loaded", async () => {
    renderSection({ planFails: true });
    expect(await screen.findByLabelText("Yearly target (€)")).toHaveValue("12000,00");
    expect(await screen.findByLabelText("Overpriced multiplier")).toBeInTheDocument();
    expect(screen.getByText(`Could not load the plan; showing ${YEAR}.`)).toBeInTheDocument();
  });

  it("prefills an unset target from the previous year's and saves nothing on load", async () => {
    const { calls } = renderSection({
      year: { year: YEAR, target: null, previous_target: "10000.00", dividends_count: true },
    });
    expect(await screen.findByLabelText("Yearly target (€)")).toHaveValue("10000,00");
    expect(screen.getByText(/last year's target/i)).toBeInTheDocument();
    expect(calls).toEqual([]);
  });

  it("reads a Dutch thousands point: 12.000 saves 12000, not 12", async () => {
    const { calls } = renderSection();
    fireEvent.change(await screen.findByLabelText("Yearly target (€)"), {
      target: { value: "12.000" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save target" }));
    expect(await screen.findByText("Settings saved")).toBeInTheDocument();
    expect(calls[0]?.body).toEqual({ target: "12000", dividends_count: true });
  });

  it("saves the multipliers as a whole document", async () => {
    const { calls } = renderSection();
    fireEvent.change(await screen.findByLabelText("Overpriced multiplier"), {
      target: { value: "2" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save multipliers" }));

    expect(await screen.findByText("Settings saved")).toBeInTheDocument();
    expect(calls).toEqual([
      {
        key: "PUT /api/v1/withdrawal/settings",
        body: { scaling: { overpriced: "2", on_price: "0.75", underpriced: "0.00" } },
      },
    ]);
  });

  it("shows an API validation error on the field and refuses text that is not a number", async () => {
    const { calls } = renderSection({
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
    fireEvent.change(await screen.findByLabelText("On price multiplier"), {
      target: { value: "9" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save multipliers" }));
    expect(await screen.findByText("Must be 3 or less")).toBeInTheDocument();
    expect(screen.queryByText("Settings saved")).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Yearly target (€)"), { target: { value: "abc" } });
    fireEvent.click(screen.getByRole("button", { name: "Save target" }));
    expect(await screen.findByText("Enter an amount such as 12000,00")).toBeInTheDocument();
    expect(calls.filter((c) => c.key.includes("years"))).toEqual([]);
  });
});
