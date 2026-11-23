import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";

const json = (body: unknown, status = 200, type = "application/json") =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": type } });

const problem = (body: unknown, status: number) => json(body, status, "application/problem+json");

type Handler = (request: Request) => Response | Promise<Response>;

function stubApi(routes: Record<string, Handler>) {
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = input instanceof Request ? input : new Request(String(input), init);
    const key = `${request.method} ${new URL(request.url).pathname}`;
    const handler = routes[key];
    if (!handler) throw new Error(`unexpected request ${key}`);
    return handler(request);
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function renderAt(path: string) {
  const router = createAppRouter(createMemoryHistory({ initialEntries: [path] }));
  render(<App router={router} />);
  return router;
}

const PASSWORD = "fake-pass-" + "phrase";

function fillForm(identifier: string, password: string, confirm: string) {
  fireEvent.change(screen.getByLabelText("E-mail or username"), {
    target: { value: identifier },
  });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: password } });
  fireEvent.change(screen.getByLabelText("Confirm password"), { target: { value: confirm } });
  fireEvent.click(screen.getByRole("button", { name: "Create account" }));
}

// No session yet: the guard sends protected pages to Login, which sends a first visit on.
const noSession = {
  "GET /api/v1/auth/session": () =>
    problem(
      {
        type: "about:blank",
        title: "Unauthorized",
        status: 401,
        detail: "Authentication required.",
        instance: "/api/v1/auth/session",
      },
      401,
    ),
};

describe("Register screen", () => {
  it("shows the password rule and the single-account explanation up front", async () => {
    stubApi({ "GET /api/v1/auth/registration": () => json({ open: true }) });
    renderAt("/register");

    expect(await screen.findByRole("heading", { name: "Create your account" })).toBeVisible();
    expect(screen.getByText("At least 12 characters. No other rules.")).toBeVisible();
    expect(screen.getByText(/one account/i)).toHaveTextContent("registration closes");
  });

  it("shows a mismatch error without calling the API", async () => {
    const fetchMock = stubApi({ "GET /api/v1/auth/registration": () => json({ open: true }) });
    renderAt("/register");
    await screen.findByRole("heading", { name: "Create your account" });

    fillForm("owner@example.com", PASSWORD, PASSWORD + "x");

    expect(await screen.findByText("Passwords don't match.")).toBeVisible();
    const posts = fetchMock.mock.calls.filter(
      ([input]) => input instanceof Request && input.method === "POST",
    );
    expect(posts).toHaveLength(0);
  });

  it("shows the API's validation errors next to their fields", async () => {
    stubApi({
      "GET /api/v1/auth/registration": () => json({ open: true }),
      "POST /api/v1/auth/register": () =>
        problem(
          {
            type: "about:blank",
            title: "Unprocessable Content",
            status: 422,
            detail: "Request validation failed.",
            instance: "/api/v1/auth/register",
            errors: [
              {
                loc: ["body", "password"],
                msg: "Password must be at least 12 characters.",
                type: "password_policy",
              },
            ],
          },
          422,
        ),
    });
    renderAt("/register");
    await screen.findByRole("heading", { name: "Create your account" });

    fillForm("owner", "short", "short");

    expect(await screen.findByText("Password must be at least 12 characters.")).toBeVisible();
    expect(screen.getByLabelText("Password")).toHaveAttribute("aria-invalid", "true");
  });

  it("creates the account and goes on to Login (registering starts no session)", async () => {
    let body: unknown;
    stubApi({
      "GET /api/v1/auth/registration": () => json({ open: body === undefined }),
      "POST /api/v1/auth/register": async (request) => {
        body = await request.json();
        return new Response(null, { status: 201 });
      },
      ...noSession,
    });
    const router = renderAt("/register");
    await screen.findByRole("heading", { name: "Create your account" });

    fillForm("owner@example.com", PASSWORD, PASSWORD);

    expect(await screen.findByRole("heading", { name: "Log in" })).toBeVisible();
    expect(router.state.location.pathname).toBe("/login");
    expect(body).toEqual({ identifier: "owner@example.com", password: PASSWORD });
  });

  it("redirects to Login once registration is closed", async () => {
    stubApi({ "GET /api/v1/auth/registration": () => json({ open: false }) });
    const router = renderAt("/register");

    expect(await screen.findByRole("heading", { name: "Log in" })).toBeVisible();
    expect(router.state.location.pathname).toBe("/login");
  });

  it("is where a first visit to the app lands", async () => {
    stubApi({ "GET /api/v1/auth/registration": () => json({ open: true }), ...noSession });
    const router = renderAt("/");

    expect(await screen.findByRole("heading", { name: "Create your account" })).toBeVisible();
    expect(router.state.location.pathname).toBe("/register");
  });
});
