import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen } from "@testing-library/react";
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

describe("Market data section", () => {
  it("loads the current values", async () => {
    renderSection(() => json(CURRENT));

    expect(await screen.findByLabelText("Minimum quote refresh interval (minutes)")).toHaveValue(
      15,
    );
    expect(screen.getByLabelText("Daily job time (Europe/Amsterdam)")).toHaveValue("18:30");
  });

  it("titles the section Market data", async () => {
    renderSection(() => json(CURRENT));

    expect(await screen.findByRole("region", { name: "Market data" })).toBeVisible();
    expect(screen.queryByText("Price fetching")).toBeNull();
  });

  it("sends the edited values and shows the saved toast", async () => {
    let sent: unknown;
    renderSection(async (request) => {
      sent = await request.json();
      return json(sent);
    });

    fireEvent.change(await screen.findByLabelText("Minimum quote refresh interval (minutes)"), {
      target: { value: "30" },
    });
    fireEvent.change(screen.getByLabelText("Daily job time (Europe/Amsterdam)"), {
      target: { value: "07:45" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByRole("status")).toHaveTextContent("Settings saved");
    expect(sent).toEqual({ min_quote_interval_minutes: 30, job_time: "07:45" });
  });

  it("refuses a fractional interval without sending", async () => {
    const put = vi.fn(() => json(CURRENT));
    renderSection(put);

    fireEvent.change(await screen.findByLabelText("Minimum quote refresh interval (minutes)"), {
      target: { value: "1.5" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(
      await screen.findByText("The minimum interval must be a whole number of minutes."),
    ).toBeVisible();
    expect(put).not.toHaveBeenCalled();
  });

  it("shows the API's message on the field for a 422", async () => {
    renderSection(() =>
      json(
        {
          type: "about:blank",
          title: "Unprocessable Content",
          status: 422,
          detail: "Request validation failed.",
          instance: "/api/v1/settings/market-data",
          errors: [
            {
              loc: ["body", "min_quote_interval_minutes"],
              msg: "Server says: out of range.",
              type: "less_than_equal",
            },
          ],
        },
        422,
        "application/problem+json",
      ),
    );

    fireEvent.change(await screen.findByLabelText("Minimum quote refresh interval (minutes)"), {
      target: { value: "5000" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText("Server says: out of range.")).toBeVisible();
    expect(screen.getByLabelText("Minimum quote refresh interval (minutes)")).toHaveAttribute(
      "aria-invalid",
      "true",
    );
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("reports an empty interval as required and sends nothing", async () => {
    const put = vi.fn(() => json(CURRENT));
    renderSection(put);

    fireEvent.change(await screen.findByLabelText("Minimum quote refresh interval (minutes)"), {
      target: { value: "" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));

    expect(await screen.findByText("The minimum interval is required.")).toBeVisible();
    expect(put).not.toHaveBeenCalled();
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
