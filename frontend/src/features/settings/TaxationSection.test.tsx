import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";

const json = (body: unknown, status = 200, type = "application/json") =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": type } });

const problem = (field: string, msg: string) =>
  json(
    {
      type: "about:blank",
      title: "Unprocessable Content",
      status: 422,
      detail: "Request validation failed.",
      errors: [{ loc: ["body", field], msg }],
    },
    422,
    "application/problem+json",
  );

type Handler = (request: Request) => Response | Promise<Response>;

const RATES_2025 = {
  year: 2025,
  deemed_return: "0.0604",
  allowance_per_person: "57684.00",
  rate: "0.36",
  fiscal_partner: false,
  owners_allocation: "1",
};
const RATES_2024 = { ...RATES_2025, year: 2024, fiscal_partner: true, owners_allocation: "0.5" };

function renderSection(
  items: unknown[],
  { missing = [], put = () => json(RATES_2025) }: { missing?: number[]; put?: Handler } = {},
) {
  const sent: { method: string; path: string; body: unknown }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const path = new URL(request.url).pathname;
      const key = `${request.method} ${path}`;
      if (key === "GET /api/v1/auth/session") return json({ identifier: "owner@example.com" });
      if (key === "GET /api/v1/system/status") return json({ status: "ok" });
      if (key === "GET /api/v1/box3/rates") return json({ items, years_without_rates: missing });
      if (request.method === "PUT" && path.startsWith("/api/v1/box3/rates/")) {
        sent.push({ method: "PUT", path, body: await request.clone().json() });
        return put(request);
      }
      if (request.method === "DELETE" && path.startsWith("/api/v1/box3/rates/")) {
        sent.push({ method: "DELETE", path, body: null });
        return new Response(null, { status: 204 });
      }
      throw new Error(`unexpected request ${key}`);
    }),
  );
  const router = createAppRouter(
    createMemoryHistory({ initialEntries: ["/settings?section=taxation"] }),
  );
  render(<App router={router} />);
  return { sent };
}

const save = () => fireEvent.click(screen.getByRole("button", { name: "Save Box 3 rates" }));
const saved = () => screen.findByText("Box 3 settings are in effect.");

describe("Taxation section", () => {
  it("is one card with the design's title, description, Add year, help line and link", async () => {
    renderSection([RATES_2025]);
    await screen.findByLabelText("Rate 2025");

    const card = screen.getByRole("region", { name: "Taxation (Box 3)" });
    expect(within(card).getByText(/The rules for each year's Box 3 estimate\./)).toBeVisible();
    expect(within(card).getByRole("button", { name: "Add year" })).toBeVisible();
    expect(within(card).getByText(/^Estimate = \(value on 1 January/)).toBeVisible();
    expect(within(card).getByRole("link", { name: "Open the Box 3 estimate" })).toHaveAttribute(
      "href",
      "/box3",
    );
    expect(within(card).getAllByRole("button", { name: /^Save/ })).toHaveLength(1);
  });

  it("lists the years newest first, with the years without rates as warning rows", async () => {
    renderSection([RATES_2025, RATES_2024], { missing: [2027, 2026] });
    await screen.findByLabelText("Rate 2025");

    const table = screen.getByRole("table", { name: "Box 3 rates per year" });
    const rows = within(table).getAllByRole("row").slice(1);
    expect(rows.map((r) => (r as HTMLTableRowElement).cells[0]?.textContent)).toEqual([
      "2027",
      "2026",
      "2025",
      "2024",
    ]);
    expect(rows[0]).toHaveTextContent("No rates set: no estimate for 2027");
    expect(within(rows[0]!).getByRole("button", { name: "Edit 2027" })).toBeVisible();
    expect(within(rows[2]!).getByRole("button", { name: "Delete 2025" })).toBeVisible();
  });

  it("shows the rates with their units inside the inputs and two decimals", async () => {
    renderSection([RATES_2025, RATES_2024]);

    const row = await screen.findByRole("row", { name: "Rates 2025" });
    expect(within(row).getByLabelText("Deemed return 2025")).toHaveValue("6,04");
    expect(within(row).getByLabelText("Tax-free allowance 2025")).toHaveValue("57.684,00");
    expect(within(row).getByLabelText("Rate 2025")).toHaveValue("36,00");
    expect(within(row).getByText("€")).toBeVisible();
    expect(within(row).getAllByText("%")).toHaveLength(2);
    expect(within(row).getByRole("switch", { name: "Fiscal partner 2025" })).not.toBeChecked();
    expect(within(row).queryByLabelText("Your allocation 2025")).toBeNull();
    const partner = screen.getByRole("row", { name: "Rates 2024" });
    expect(within(partner).getByLabelText("Your allocation 2024")).toHaveValue("50,00");
  });

  it("saves every edited row with one button and sends fractions", async () => {
    const { sent } = renderSection([RATES_2025, RATES_2024]);

    fireEvent.change(await screen.findByLabelText("Rate 2025"), { target: { value: "10,5" } });
    fireEvent.change(screen.getByLabelText("Tax-free allowance 2024"), {
      target: { value: "57.000" },
    });
    save();

    await saved();
    expect(sent).toEqual([
      {
        method: "PUT",
        path: "/api/v1/box3/rates/2025",
        body: {
          deemed_return: "0.0604",
          allowance_per_person: "57684.00",
          rate: "0.105",
          fiscal_partner: false,
        },
      },
      {
        method: "PUT",
        path: "/api/v1/box3/rates/2024",
        body: {
          deemed_return: "0.0604",
          allowance_per_person: "57000",
          rate: "0.36",
          fiscal_partner: true,
          owners_allocation: "0.5",
        },
      },
    ]);
  });

  it("sends only the rows that changed", async () => {
    const { sent } = renderSection([RATES_2025, RATES_2024]);

    fireEvent.change(await screen.findByLabelText("Rate 2024"), { target: { value: "32" } });
    save();

    await saved();
    expect(sent.map((s) => s.path)).toEqual(["/api/v1/box3/rates/2024"]);
  });

  it("fills a year without rates from its Edit button", async () => {
    const { sent } = renderSection([], { missing: [2026] });

    fireEvent.click(await screen.findByRole("button", { name: "Edit 2026" }));
    fireEvent.change(screen.getByLabelText("Deemed return 2026"), { target: { value: "6" } });
    fireEvent.change(screen.getByLabelText("Tax-free allowance 2026"), {
      target: { value: "1100" },
    });
    fireEvent.change(screen.getByLabelText("Rate 2026"), { target: { value: "36" } });
    save();

    await saved();
    expect(sent).toEqual([
      {
        method: "PUT",
        path: "/api/v1/box3/rates/2026",
        body: {
          deemed_return: "0.06",
          allowance_per_person: "1100",
          rate: "0.36",
          fiscal_partner: false,
        },
      },
    ]);
  });

  it("adds a year with Add year", async () => {
    const { sent } = renderSection([]);

    fireEvent.click(await screen.findByRole("button", { name: "Add year" }));
    fireEvent.change(screen.getByLabelText("Year"), { target: { value: "2023" } });
    fireEvent.change(screen.getByLabelText("Deemed return 2023"), { target: { value: "6,17" } });
    fireEvent.change(screen.getByLabelText("Tax-free allowance 2023"), {
      target: { value: "57.000" },
    });
    fireEvent.change(screen.getByLabelText("Rate 2023"), { target: { value: "32" } });
    save();

    await saved();
    expect(sent.map((s) => s.path)).toEqual(["/api/v1/box3/rates/2023"]);
    expect(screen.queryByLabelText("Year")).toBeNull();
  });

  it("refuses to add a year that already has rates, without sending", async () => {
    const { sent } = renderSection([RATES_2025]);

    fireEvent.click(await screen.findByRole("button", { name: "Add year" }));
    fireEvent.change(screen.getByLabelText("Year"), { target: { value: "2025" } });
    save();

    expect(await screen.findByText(/Rates for 2025 already exist/)).toBeVisible();
    expect(screen.getByRole("alert")).toHaveTextContent("Nothing was saved");
    expect(sent).toEqual([]);
    const ids = Array.from(document.querySelectorAll("[id]")).map((e) => e.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it("asks for the allocation only with a fiscal partner and sends it as a fraction", async () => {
    const { sent } = renderSection([RATES_2025]);

    fireEvent.click(await screen.findByRole("switch", { name: "Fiscal partner 2025" }));
    const allocation = screen.getByLabelText("Your allocation 2025");
    expect(allocation).toHaveAttribute("placeholder", "50");
    fireEvent.change(allocation, { target: { value: "60" } });
    save();

    await saved();
    expect(sent[0]?.body).toMatchObject({ fiscal_partner: true, owners_allocation: "0.6" });
  });

  it.each([
    ["36", "0.36"],
    ["6.04", "0.0604"],
    ["6,04", "0.0604"],
    [".5", "0.005"],
  ])("converts %s to the fraction %s", async (typed, fraction) => {
    const { sent } = renderSection([{ ...RATES_2025, deemed_return: "0.05" }]);

    fireEvent.change(await screen.findByLabelText("Deemed return 2025"), {
      target: { value: typed },
    });
    save();

    await saved();
    expect((sent[0]?.body as { deemed_return: string }).deemed_return).toBe(fraction);
  });

  it.each(["5e-1", "1e2", "+5", "abc"])(
    "refuses %s beside the field without sending",
    async (typed) => {
      const { sent } = renderSection([RATES_2025]);

      const input = await screen.findByLabelText("Rate 2025");
      fireEvent.change(input, { target: { value: typed } });
      save();

      expect(await screen.findByText("Enter a percentage, like 36,00.")).toBeVisible();
      expect(input).toHaveAccessibleDescription(/Enter a percentage, like 36,00\./);
      expect(screen.getByRole("alert")).toHaveTextContent("Fix the field below and save again.");
      expect(sent).toEqual([]);
    },
  );

  it("clears a local error when the field is edited", async () => {
    renderSection([RATES_2025]);
    const input = await screen.findByLabelText("Rate 2025");
    fireEvent.change(input, { target: { value: "abc" } });
    save();
    await screen.findByText("Enter a percentage, like 36,00.");

    fireEvent.change(input, { target: { value: "36" } });

    expect(screen.queryByText("Enter a percentage, like 36,00.")).toBeNull();
    expect(input).not.toBeInvalid();
  });

  it("shows the API's message on the field it names", async () => {
    renderSection([RATES_2025], { put: () => problem("rate", "Rate must be between 0 and 1.") });

    fireEvent.change(await screen.findByLabelText("Rate 2025"), { target: { value: "136" } });
    save();

    expect(await screen.findByText("Rate must be between 0 and 1.")).toBeVisible();
    expect(screen.getByLabelText("Rate 2025")).toHaveAccessibleDescription(
      /Rate must be between 0 and 1\./,
    );
    expect(screen.queryByText("Box 3 settings are in effect.")).toBeNull();
  });

  it("names a refused field the table does not show in the alert", async () => {
    renderSection([RATES_2025], {
      put: () => problem("owners_allocation", "Allocation needs a partner."),
    });

    fireEvent.change(await screen.findByLabelText("Rate 2025"), { target: { value: "30" } });
    save();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "2025: Your allocation: Allocation needs a partner.",
    );
  });

  it("keeps the refused year's typed values and its error when another year saved", async () => {
    const { sent } = renderSection([RATES_2025, RATES_2024], {
      put: (request) =>
        request.url.endsWith("/2024")
          ? problem("rate", "Rate must be between 0 and 1.")
          : json(RATES_2025),
    });

    fireEvent.change(await screen.findByLabelText("Rate 2025"), { target: { value: "10" } });
    fireEvent.change(screen.getByLabelText("Rate 2024"), { target: { value: "136" } });
    save();

    expect(await screen.findByText("Rate must be between 0 and 1.")).toBeVisible();
    await vi.waitFor(() => expect(sent.length).toBe(2));
    // The refetch after the saved year must not wipe the refused row.
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(screen.getByLabelText("Rate 2024")).toHaveValue("136");
    expect(screen.getByLabelText("Rate 2024")).toHaveAccessibleDescription(
      /Rate must be between 0 and 1\./,
    );
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("Not everything was saved");
    expect(alert).toHaveTextContent("2025 was saved.");
    expect(alert).toHaveTextContent("Fix the field below and save again.");
    expect(screen.queryByText("Box 3 settings are in effect.")).toBeNull();
  });

  it("stops saying a year was saved once a later save is refused before any request", async () => {
    const { sent } = renderSection([RATES_2025, RATES_2024], {
      put: (request) =>
        request.url.endsWith("/2024")
          ? problem("rate", "Rate must be between 0 and 1.")
          : json(RATES_2025),
    });
    fireEvent.change(await screen.findByLabelText("Rate 2025"), { target: { value: "10" } });
    fireEvent.change(screen.getByLabelText("Rate 2024"), { target: { value: "136" } });
    save();
    await vi.waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("2025 was saved."));

    fireEvent.change(screen.getByLabelText("Rate 2024"), { target: { value: "abc" } });
    const requests = sent.length;
    save();

    await vi.waitFor(() =>
      expect(screen.getByLabelText("Rate 2024")).toHaveAccessibleDescription(/./),
    );
    expect(sent.length).toBe(requests);
    expect(screen.queryByText(/2025 was saved/)).toBeNull();
  });

  it("keeps unsaved edits in the other rows when a year is deleted", async () => {
    renderSection([RATES_2025, RATES_2024]);

    fireEvent.change(await screen.findByLabelText("Rate 2024"), { target: { value: "12,5" } });
    fireEvent.click(screen.getByRole("button", { name: "Delete 2025" }));
    const dialog = screen.getByRole("alertdialog", { name: "Delete the 2025 rates?" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Delete rates" }));

    expect(await screen.findByText("2025 has no rates now.")).toBeVisible();
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect(screen.getByLabelText("Rate 2024")).toHaveValue("12,5");
  });

  it("deletes a year after confirming", async () => {
    const { sent } = renderSection([RATES_2025]);

    fireEvent.click(await screen.findByRole("button", { name: "Delete 2025" }));
    const dialog = screen.getByRole("alertdialog", { name: "Delete the 2025 rates?" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Delete rates" }));

    expect(await screen.findByText("2025 has no rates now.")).toBeVisible();
    expect(sent).toEqual([{ method: "DELETE", path: "/api/v1/box3/rates/2025", body: null }]);
  });

  it("explains the empty state when no year is listed", async () => {
    renderSection([]);

    expect(await screen.findByText(/Belastingdienst/)).toBeVisible();
  });

  it("says so when the rates cannot be loaded", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const request = input instanceof Request ? input : new Request(String(input), init);
        const path = new URL(request.url).pathname;
        if (path === "/api/v1/auth/session") return json({ identifier: "owner@example.com" });
        return json({ title: "Error", status: 500 }, 500, "application/problem+json");
      }),
    );
    const router = createAppRouter(
      createMemoryHistory({ initialEntries: ["/settings?section=taxation"] }),
    );
    render(<App router={router} />);

    expect(await screen.findByRole("alert")).toHaveTextContent("Could not load the Box 3 rates.");
  });
});
