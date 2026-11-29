import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";

const json = (body: unknown, status = 200, type = "application/json") =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": type } });

type Handler = (request: Request) => Response | Promise<Response>;

const CURRENT = { min_quote_interval_minutes: 15, job_time: "18:30" };

function renderSection(put: Handler) {
  const routes: Record<string, Handler> = {
    "GET /api/v1/auth/session": () => json({ identifier: "owner@example.com" }),
    "GET /api/v1/system/status": () => json({ status: "ok" }),
    "GET /api/v1/settings/market-data": () => json(CURRENT),
    "PUT /api/v1/settings/market-data": put,
  };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(String(input), init);
      const key = `${request.method} ${new URL(request.url).pathname}`;
      const handler = routes[key];
      if (!handler) throw new Error(`unexpected request ${key}`);
      return handler(request);
    }),
  );
  const router = createAppRouter(
    createMemoryHistory({ initialEntries: ["/settings?section=market-data"] }),
  );
  render(<App router={router} />);
}

const save = () =>
  fireEvent.click(screen.getByRole("button", { name: "Save market data settings" }));
const interval = () => screen.findByLabelText("Minimum quote refresh interval");

describe("Market data section", () => {
  it("is one card with the design's title, description, fields and save", async () => {
    renderSection(() => json(CURRENT));

    expect(await interval()).toHaveValue("15");
    const card = screen.getByRole("region", { name: "Market data" });
    expect(
      within(card).getByText("How often prices are fetched from the data provider."),
    ).toBeVisible();
    expect(screen.getByLabelText("Minimum quote refresh interval")).toHaveAccessibleDescription(
      /at most this often.*minutes/,
    );
    expect(screen.getByLabelText("Daily price update")).toHaveValue("18:30");
    expect(screen.getByLabelText("Daily price update")).toHaveAccessibleDescription(
      "Time the daily closing prices are fetched.",
    );
    expect(screen.getByRole("button", { name: "Save market data settings" })).toBeVisible();
  });

  it("sends the edited values and confirms with the Settings saved toast", async () => {
    let sent: unknown;
    renderSection(async (request) => {
      sent = await request.json();
      return json({ min_quote_interval_minutes: 30, job_time: "07:45" });
    });

    fireEvent.change(await interval(), { target: { value: "30" } });
    fireEvent.change(screen.getByLabelText("Daily price update"), { target: { value: "07:45" } });
    save();

    // sonner mounts a toast hidden and reveals it on the next frame; wait for that, not just the text.
    await waitFor(() => expect(screen.getByText("Settings saved")).toBeVisible());
    expect(screen.getByText("Market data settings are in effect.")).toBeVisible();
    expect(sent).toEqual({ min_quote_interval_minutes: 30, job_time: "07:45" });
  });

  it("gives the Settings saved toast a Close button, as in the design", async () => {
    renderSection(() => json(CURRENT));

    fireEvent.change(await interval(), { target: { value: "30" } });
    save();

    const toast = (await screen.findByText("Settings saved")).closest("[data-sonner-toast]");
    fireEvent.click(within(toast as HTMLElement).getByRole("button", { name: "Close" }));

    await waitFor(() => expect(screen.queryByText("Settings saved")).toBeNull());
  });

  it.each([
    ["1,5", "Enter a whole number of minutes, like 15."],
    ["", "Enter the minutes."],
  ])("refuses the interval %j beside the field without sending", async (typed, message) => {
    const put = vi.fn(() => json(CURRENT));
    renderSection(put);

    fireEvent.change(await interval(), { target: { value: typed } });
    save();

    expect(await screen.findByText(message)).toBeVisible();
    expect(screen.getByRole("alert")).toHaveTextContent("Nothing was saved");
    expect(put).not.toHaveBeenCalled();
  });

  it("refuses a time that is not HH:MM", async () => {
    const put = vi.fn(() => json(CURRENT));
    renderSection(put);

    fireEvent.change(await screen.findByLabelText("Daily price update"), {
      target: { value: "25:00" },
    });
    save();

    expect(await screen.findByText("Enter a time, like 22:00.")).toBeVisible();
    expect(put).not.toHaveBeenCalled();
  });

  it("shows the API's message on the field for a 422", async () => {
    renderSection(() =>
      json(
        {
          type: "about:blank",
          title: "Unprocessable",
          status: 422,
          detail: "invalid",
          errors: [
            {
              loc: ["body", "min_quote_interval_minutes"],
              msg: "Server says: out of range.",
              type: "value_error",
            },
          ],
        },
        422,
        "application/problem+json",
      ),
    );

    fireEvent.change(await interval(), { target: { value: "5000" } });
    save();

    expect(await screen.findByText("Server says: out of range.")).toBeVisible();
    expect(screen.getByLabelText("Minimum quote refresh interval")).toBeInvalid();
    expect(screen.queryByText("Settings saved")).toBeNull();
  });

  it("says so when the settings cannot be loaded", async () => {
    const routes: Record<string, Handler> = {
      "GET /api/v1/auth/session": () => json({ identifier: "owner@example.com" }),
      "GET /api/v1/system/status": () => json({ status: "ok" }),
      "GET /api/v1/settings/market-data": () => json({ detail: "boom" }, 500),
    };
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const request = input instanceof Request ? input : new Request(String(input), init);
        return (
          routes[`${request.method} ${new URL(request.url).pathname}`] ?? (() => json({}, 404))
        )(request);
      }),
    );
    const router = createAppRouter(
      createMemoryHistory({ initialEntries: ["/settings?section=market-data"] }),
    );
    render(<App router={router} />);

    expect(await screen.findByText("Could not load the market data settings.")).toBeVisible();
  });
});
