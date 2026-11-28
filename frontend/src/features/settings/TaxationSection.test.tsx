import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";

const json = (body: unknown, status = 200, type = "application/json") =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": type } });

type Handler = (request: Request) => Response | Promise<Response>;

const RATES_2025 = {
  year: 2025,
  deemed_return: "0.0604",
  allowance_per_person: "1000.00",
  rate: "0.1",
  fiscal_partner: false,
  owners_allocation: "1",
};
const RATES_2024 = { ...RATES_2025, year: 2024, fiscal_partner: true, owners_allocation: "0.5" };

function renderSection(items: unknown[], put: Handler = () => json(RATES_2025)) {
  const routes: Record<string, Handler> = {
    "GET /api/v1/auth/session": () => json({ identifier: "owner@example.com" }),
    "GET /api/v1/system/status": () => json({ status: "ok" }),
    "GET /api/v1/box3/rates": () => json({ items }),
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const path = new URL(request.url).pathname;
      if (request.method === "PUT" && path.startsWith("/api/v1/box3/rates/")) return put(request);
      const handler = routes[`${request.method} ${path}`];
      if (!handler) throw new Error(`unexpected request ${request.method} ${path}`);
      return handler(request);
    }),
  );
  const router = createAppRouter(
    createMemoryHistory({ initialEntries: ["/settings?section=taxation"] }),
  );
  render(<App router={router} />);
}

describe("Taxation section", () => {
  it("lists each year's rates as percentages", async () => {
    renderSection([RATES_2025, RATES_2024]);

    const row = await screen.findByRole("row", { name: /2025/ });
    expect(within(row).getByLabelText("Deemed return % 2025")).toHaveValue("6,04");
    expect(within(row).getByLabelText("Allowance per person € 2025")).toHaveValue("1000,00");
    expect(within(row).getByLabelText("Rate % 2025")).toHaveValue("10");
    expect(within(row).getByLabelText("Fiscal partner 2025")).not.toBeChecked();
    expect(within(row).queryByLabelText("Your allocation % 2025")).toBeNull();
    const partnerRow = screen.getByRole("row", { name: /2024/ });
    expect(within(partnerRow).getByLabelText("Your allocation % 2024")).toHaveValue("50");
  });

  it("shows a 50 placeholder on a blank allocation and no raw scale", async () => {
    renderSection([{ ...RATES_2025, deemed_return: "0.060400", allowance_per_person: "57000.00" }]);

    expect(await screen.findByLabelText("Deemed return % 2025")).toHaveValue("6,04");
    expect(screen.getByLabelText("Allowance per person € 2025")).toHaveValue("57000,00");
    fireEvent.click(screen.getByLabelText("Fiscal partner 2025"));
    expect(screen.getByLabelText("Your allocation % 2025")).toHaveAttribute("placeholder", "50");
  });

  it("refuses to add a year that already has rates, without sending", async () => {
    const put = vi.fn(() => json(RATES_2025));
    renderSection([RATES_2025], put);

    fireEvent.click(await screen.findByRole("button", { name: "Add year" }));
    fireEvent.change(screen.getByLabelText("Year"), { target: { value: "2025" } });
    fireEvent.click(screen.getAllByRole("button", { name: "Save 2025" })[1]!);

    expect(await screen.findByText(/Rates for 2025 already exist/)).toBeVisible();
    expect(put).not.toHaveBeenCalled();
    const ids = Array.from(document.querySelectorAll("[id]")).map((e) => e.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it("refuses a year that is not a whole number, without sending", async () => {
    const put = vi.fn(() => json(RATES_2025));
    renderSection([RATES_2025], put);

    fireEvent.click(await screen.findByRole("button", { name: "Add year" }));
    fireEvent.change(screen.getByLabelText("Year"), { target: { value: "2026.5" } });
    fireEvent.click(screen.getAllByRole("button", { name: /^Save/ }).at(-1)!);

    expect(await screen.findByText("Enter the year as a whole number.")).toBeVisible();
    expect(put).not.toHaveBeenCalled();
  });

  it("clears a local error when the field is edited", async () => {
    renderSection([RATES_2025]);

    const input = await screen.findByLabelText("Rate % 2025");
    fireEvent.change(input, { target: { value: "abc" } });
    fireEvent.click(screen.getByRole("button", { name: "Save 2025" }));
    await screen.findByText(/Enter a percentage/);
    fireEvent.change(input, { target: { value: "10" } });

    expect(screen.queryByText(/Enter a percentage/)).toBeNull();
  });

  it("explains the empty state", async () => {
    renderSection([]);

    expect(await screen.findByText(/Belastingdienst/)).toBeVisible();
  });

  it("edits a year and sends fractions", async () => {
    let sent: unknown;
    let url = "";
    renderSection([RATES_2025], async (request) => {
      sent = await request.json();
      url = new URL(request.url).pathname;
      return json(RATES_2025);
    });

    fireEvent.change(await screen.findByLabelText("Rate % 2025"), { target: { value: "10.5" } });
    fireEvent.click(screen.getByRole("button", { name: "Save 2025" }));

    expect(await screen.findByRole("status")).toHaveTextContent("Settings saved");
    expect(url).toBe("/api/v1/box3/rates/2025");
    expect(sent).toEqual({
      deemed_return: "0.0604",
      allowance_per_person: "1000.00",
      rate: "0.105",
      fiscal_partner: false,
    });
  });

  it("reads a Dutch thousands point in the allowance: 57.000 sends 57000", async () => {
    let sent: { allowance_per_person?: string } = {};
    renderSection([RATES_2025], async (request) => {
      sent = (await request.json()) as typeof sent;
      return json(RATES_2025);
    });

    fireEvent.change(await screen.findByLabelText("Allowance per person € 2025"), {
      target: { value: "57.000" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save 2025" }));

    expect(await screen.findByRole("status")).toHaveTextContent("Settings saved");
    expect(sent.allowance_per_person).toBe("57000");
  });

  it("adds a year", async () => {
    let sent: unknown;
    let url = "";
    renderSection([], async (request) => {
      sent = await request.json();
      url = new URL(request.url).pathname;
      return json(RATES_2025);
    });

    fireEvent.click(await screen.findByRole("button", { name: "Add year" }));
    fireEvent.change(screen.getByLabelText("Year"), { target: { value: "2026" } });
    fireEvent.change(screen.getByLabelText("Deemed return % 2026"), { target: { value: "6" } });
    fireEvent.change(screen.getByLabelText("Allowance per person € 2026"), {
      target: { value: "1100" },
    });
    fireEvent.change(screen.getByLabelText("Rate % 2026"), { target: { value: "10" } });
    fireEvent.click(screen.getByRole("button", { name: "Save 2026" }));

    expect(await screen.findByRole("status")).toHaveTextContent("Settings saved");
    expect(url).toBe("/api/v1/box3/rates/2026");
    expect(sent).toEqual({
      deemed_return: "0.06",
      allowance_per_person: "1100",
      rate: "0.1",
      fiscal_partner: false,
    });
  });

  it("shows the allocation field only with a partner and sends it as a fraction", async () => {
    let sent: unknown;
    renderSection([RATES_2025], async (request) => {
      sent = await request.json();
      return json(RATES_2025);
    });

    fireEvent.click(await screen.findByLabelText("Fiscal partner 2025"));
    fireEvent.change(screen.getByLabelText("Your allocation % 2025"), { target: { value: "60" } });
    fireEvent.click(screen.getByRole("button", { name: "Save 2025" }));
    await screen.findByRole("status");
    expect(sent).toMatchObject({ fiscal_partner: true, owners_allocation: "0.6" });

    fireEvent.click(screen.getByLabelText("Fiscal partner 2025"));
    expect(screen.queryByLabelText("Your allocation % 2025")).toBeNull();
  });

  it("shows the API's message on the field it names", async () => {
    renderSection([RATES_2025], () =>
      json(
        {
          type: "about:blank",
          title: "Unprocessable Content",
          status: 422,
          detail: "Request validation failed.",
          errors: [{ loc: ["body", "rate"], msg: "Rate must be between 0 and 1." }],
        },
        422,
        "application/problem+json",
      ),
    );

    fireEvent.click(await screen.findByRole("button", { name: "Save 2025" }));

    expect(await screen.findByText("Rate must be between 0 and 1.")).toBeVisible();
    expect(screen.queryByRole("status")).toBeNull();
  });

  it.each([
    ["36", "0.36"],
    ["6.04", "0.0604"],
    ["6,04", "0.0604"],
    [".5", "0.005"],
  ])("converts %s to the fraction %s", async (typed, fraction) => {
    let sent: { deemed_return?: string } = {};
    renderSection([RATES_2025], async (request) => {
      sent = await request.json();
      return json(RATES_2025);
    });

    fireEvent.change(await screen.findByLabelText("Deemed return % 2025"), {
      target: { value: typed },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save 2025" }));

    await screen.findByRole("status");
    expect(sent.deemed_return).toBe(fraction);
  });

  it.each(["5e-1", "1e2", "+5", "abc"])("refuses %s without sending", async (typed) => {
    const put = vi.fn(() => json(RATES_2025));
    renderSection([RATES_2025], put);

    const input = await screen.findByLabelText("Rate % 2025");
    fireEvent.change(input, { target: { value: typed } });
    fireEvent.click(screen.getByRole("button", { name: "Save 2025" }));

    const message = await screen.findByText(/Enter a percentage such as 5,5/);
    expect(input).toHaveAccessibleDescription(message.textContent ?? "");
    expect(put).not.toHaveBeenCalled();
  });

  it("links the API's field message to its input", async () => {
    renderSection([RATES_2025], () =>
      json(
        {
          type: "about:blank",
          title: "Unprocessable Content",
          status: 422,
          detail: "Request validation failed.",
          errors: [{ loc: ["body", "rate"], msg: "Rate must be between 0 and 1." }],
        },
        422,
        "application/problem+json",
      ),
    );

    fireEvent.click(await screen.findByRole("button", { name: "Save 2025" }));

    await screen.findByText("Rate must be between 0 and 1.");
    expect(screen.getByLabelText("Rate % 2025")).toHaveAccessibleDescription(
      "Rate must be between 0 and 1.",
    );
  });

  it("shows an error on a field the table does not render as a row message", async () => {
    renderSection([RATES_2025], () =>
      json(
        {
          type: "about:blank",
          title: "Unprocessable Content",
          status: 422,
          detail: "Request validation failed.",
          errors: [{ loc: ["body", "owners_allocation"], msg: "Allocation needs a partner." }],
        },
        422,
        "application/problem+json",
      ),
    );

    fireEvent.click(await screen.findByRole("button", { name: "Save 2025" }));

    const message = await screen.findByText(/Allocation needs a partner\./);
    expect(message).toHaveTextContent("Your allocation %: Allocation needs a partner.");
  });
});
