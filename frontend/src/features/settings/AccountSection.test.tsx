import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";

const json = (body: unknown, status = 200, type = "application/json") =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": type } });

const problem = (body: unknown, status: number) => json(body, status, "application/problem+json");

type Handler = (request: Request) => Response | Promise<Response>;

const CURRENT = "old-fake-" + "passphrase";
const NEW = "new-fake-" + "passphrase";

function renderSettings(changePassword: Handler) {
  const routes: Record<string, Handler> = {
    "GET /api/v1/auth/session": () => json({ identifier: "owner@example.com" }),
    "GET /api/v1/system/status": () => json({ status: "ok" }),
    "PUT /api/v1/auth/password": changePassword,
  };
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = input instanceof Request ? input : new Request(String(input), init);
    const key = `${request.method} ${new URL(request.url).pathname}`;
    const handler = routes[key];
    if (!handler) throw new Error(`unexpected request ${key}`);
    return handler(request);
  });
  vi.stubGlobal("fetch", fetchMock);
  const router = createAppRouter(createMemoryHistory({ initialEntries: ["/settings"] }));
  render(<App router={router} />);
  return fetchMock;
}

async function fillForm(current: string, next: string, confirm: string) {
  fireEvent.change(await screen.findByLabelText("Current password"), {
    target: { value: current },
  });
  fireEvent.change(screen.getByLabelText("New password"), { target: { value: next } });
  fireEvent.change(screen.getByLabelText("Confirm new password"), { target: { value: confirm } });
  fireEvent.click(screen.getByRole("button", { name: "Change password" }));
}

const noContent = () => new Response(null, { status: 204 });

describe("Account section: change password", () => {
  it("is the Account section of Settings", async () => {
    renderSettings(noContent);

    const card = await screen.findByRole("region", { name: "Account" });
    expect(card).toHaveTextContent("Changing it signs you out in every other browser.");
    expect(screen.getByRole("group", { name: "Change password" })).toBeVisible();
    expect(screen.getByLabelText("Current password")).toHaveAttribute("type", "password");
    expect(screen.getByLabelText("New password")).toHaveAttribute("type", "password");
    expect(screen.getByLabelText("Confirm new password")).toHaveAttribute("type", "password");
  });

  it("refuses a confirmation that does not match, without calling the API", async () => {
    const fetchMock = renderSettings(noContent);

    await fillForm(CURRENT, NEW, NEW + "x");

    expect(await screen.findByText("Passwords don't match.")).toBeVisible();
    const calls = fetchMock.mock.calls.map(([input]) => String((input as Request).method));
    expect(calls).not.toContain("PUT");
  });

  it("sends the passwords and shows the saved toast", async () => {
    let sent: unknown;
    renderSettings(async (request) => {
      sent = await request.json();
      return noContent();
    });

    await fillForm(CURRENT, NEW, NEW);

    expect(await screen.findByText("Password changed")).toBeVisible();
    expect(screen.getByText("Every other browser is signed out.")).toBeVisible();
    expect(sent).toEqual({ current_password: CURRENT, new_password: NEW });
    expect(screen.getByLabelText("Current password")).toHaveValue("");
  });

  it("shows a wrong current password inline", async () => {
    renderSettings(() =>
      problem(
        {
          type: "about:blank",
          title: "Bad Request",
          status: 400,
          detail: "Current password is incorrect.",
          instance: "/api/v1/auth/password",
        },
        400,
      ),
    );

    await fillForm(CURRENT + "x", NEW, NEW);

    expect(await screen.findByText("Current password is incorrect.")).toBeVisible();
    expect(screen.getByLabelText("Current password")).toHaveAttribute("aria-invalid", "true");
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("drops a stale API error when the mismatch error appears", async () => {
    renderSettings(() =>
      problem(
        {
          type: "about:blank",
          title: "Bad Request",
          status: 400,
          detail: "Current password is incorrect.",
          instance: "/api/v1/auth/password",
        },
        400,
      ),
    );
    await fillForm(CURRENT + "x", NEW, NEW);
    expect(await screen.findByText("Current password is incorrect.")).toBeVisible();

    fireEvent.change(screen.getByLabelText("Confirm new password"), {
      target: { value: NEW + "x" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Change password" }));

    expect(await screen.findByText("Passwords don't match.")).toBeVisible();
    expect(screen.queryByText("Current password is incorrect.")).toBeNull();
  });

  it("shows a policy error on the new password", async () => {
    renderSettings(() =>
      problem(
        {
          type: "about:blank",
          title: "Unprocessable Content",
          status: 422,
          detail: "Request validation failed.",
          instance: "/api/v1/auth/password",
          errors: [
            {
              loc: ["body", "new_password"],
              msg: "Password must be at least 12 characters.",
              type: "password_policy",
            },
          ],
        },
        422,
      ),
    );

    await fillForm(CURRENT, "short", "short");

    expect(await screen.findByText("Password must be at least 12 characters.")).toBeVisible();
    expect(screen.getByLabelText("New password")).toHaveAttribute("aria-invalid", "true");
  });
});
