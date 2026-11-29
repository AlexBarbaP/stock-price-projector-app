import { createMemoryHistory } from "@tanstack/react-router";
import { fireEvent, render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "@/App";
import { createAppRouter } from "@/router";

const json = (body: unknown, status = 200, type = "application/json") =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": type } });

const wrongCredentials = () =>
  json(
    {
      type: "about:blank",
      title: "Unauthorized",
      status: 401,
      detail: "Wrong username or password.",
      instance: "/api/v1/auth/login",
    },
    401,
    "application/problem+json",
  );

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

const closed = { "GET /api/v1/auth/registration": () => json({ open: false }) };
const startPage = {
  ...closed,
  "GET /api/v1/auth/session": () => json({ identifier: "owner@example.com" }),
  "GET /api/v1/system/status": () => json({ status: "ok", database: "ready" }),
};

function renderAt(path: string) {
  const router = createAppRouter(createMemoryHistory({ initialEntries: [path] }));
  render(<App router={router} />);
  return router;
}

const PASSWORD = "fake-pass-" + "phrase";

async function logIn(identifier = "owner@example.com", password = PASSWORD) {
  await screen.findByRole("heading", { name: "Log in" });
  fireEvent.change(screen.getByLabelText("E-mail or username"), {
    target: { value: identifier },
  });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: password } });
  fireEvent.click(screen.getByRole("button", { name: "Log in" }));
}

describe("Login screen", () => {
  it("logs in with identifier and password and lands on the start page", async () => {
    let body: unknown;
    stubApi({
      ...startPage,
      "POST /api/v1/auth/login": async (request) => {
        body = await request.json();
        return new Response(null, { status: 204 });
      },
    });
    const router = renderAt("/login");

    await logIn();

    expect(await screen.findByRole("heading", { level: 1, name: "Dashboard" })).toBeVisible();
    expect(router.state.location.pathname).toBe("/");
    expect(body).toEqual({ identifier: "owner@example.com", password: PASSWORD });
  });

  it("shows one generic error for wrong credentials, on no field", async () => {
    stubApi({ ...closed, "POST /api/v1/auth/login": wrongCredentials });
    const router = renderAt("/login");

    await logIn("owner", "wrong-" + "guess-123");

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveAttribute("data-tone", "error");
    expect(alert).toHaveTextContent("Wrong username or password");
    expect(alert).not.toHaveTextContent("Wrong username or password.");
    expect(alert).toHaveTextContent("Check both and try again.");
    // The alert sits under the heading, above the first field.
    expect(
      alert.compareDocumentPosition(screen.getByLabelText("E-mail or username")) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
    expect(screen.getByLabelText("E-mail or username")).not.toHaveAttribute("aria-invalid");
    expect(screen.getByLabelText("Password")).not.toHaveAttribute("aria-invalid");
    expect(router.state.location.pathname).toBe("/login");
  });

  it("shows the submitting state while the login is in flight", async () => {
    stubApi({ ...closed, "POST /api/v1/auth/login": () => new Promise<Response>(() => {}) });
    renderAt("/login");

    await logIn();

    const button = await screen.findByRole("button", { name: "Logging in…" });
    expect(button).toBeDisabled();
    expect(button.closest("form")).toHaveAttribute("aria-busy", "true");
    expect(screen.getByLabelText("E-mail or username")).toBeDisabled();
    expect(screen.getByLabelText("Password")).toBeDisabled();
  });

  it("shows the design's empty form: placeholder, wordmark and footer line", async () => {
    stubApi(closed);
    renderAt("/login");

    await screen.findByRole("heading", { name: "Log in" });
    expect(screen.getByLabelText("E-mail or username")).toHaveAttribute(
      "placeholder",
      "owner@example.com",
    );
    expect(screen.getByLabelText("Password")).not.toBeDisabled();
    expect(screen.getByText("Stock Price Projector")).toBeVisible();
    expect(screen.getByText("Single-user app running on this computer.")).toBeVisible();
  });

  it("shows another failure as an error alert too", async () => {
    stubApi({
      ...closed,
      "POST /api/v1/auth/login": () =>
        json({ type: "about:blank", title: "Error", status: 500 }, 500, "application/problem+json"),
    });
    renderAt("/login");

    await logIn();

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveAttribute("data-tone", "error");
    expect(alert).toHaveTextContent("Something went wrong. Try again.");
  });

  it("shows the session-expired notice when sent here after an expiry", async () => {
    stubApi(closed);
    renderAt("/login?redirect=%2F&expired=1");

    const notice = await screen.findByRole("status");
    expect(notice).toHaveTextContent("Your session expired. Log in again to continue.");
    expect(notice).toHaveAttribute("data-tone", "info");
  });

  it("shows no notice on a plain visit", async () => {
    stubApi(closed);
    renderAt("/login");

    await screen.findByRole("heading", { name: "Log in" });
    expect(screen.queryByText(/session expired/i)).toBeNull();
  });

  it("returns to the redirect target after login", async () => {
    stubApi({ ...closed, "POST /api/v1/auth/login": () => new Response(null, { status: 204 }) });
    const router = renderAt("/login?redirect=%2Fsettings%3Fsection%3Daccount&expired=1");

    await logIn();

    await vi.waitFor(() => expect(router.state.location.pathname).toBe("/settings"));
    expect(router.state.location.searchStr).toBe("?section=account");
  });

  it.each(["https://evil.example.com/", "//evil.example.com/", "settings"])(
    "ignores a redirect target outside the app (%s) and lands on the start page",
    async (target) => {
      stubApi({
        ...startPage,
        "POST /api/v1/auth/login": () => new Response(null, { status: 204 }),
      });
      const router = renderAt(`/login?redirect=${encodeURIComponent(target)}`);

      await logIn();

      expect(await screen.findByRole("heading", { level: 1, name: "Dashboard" })).toBeVisible();
      expect(router.state.location.pathname).toBe("/");
    },
  );

  it("sends the owner to Register while registration is open", async () => {
    stubApi({ "GET /api/v1/auth/registration": () => json({ open: true }) });
    const router = renderAt("/login");

    expect(await screen.findByRole("heading", { name: "Create your account" })).toBeVisible();
    expect(router.state.location.pathname).toBe("/register");
  });
});

describe("Log out", () => {
  it("ends the session and goes to Login", async () => {
    const logOut = vi.fn(() => new Response(null, { status: 204 }));
    stubApi({ ...startPage, "POST /api/v1/auth/logout": logOut });
    const router = renderAt("/");
    await screen.findByRole("heading", { level: 1, name: "Dashboard" });

    fireEvent.click(screen.getByRole("button", { name: "Log out" }));

    expect(await screen.findByRole("heading", { name: "Log in" })).toBeVisible();
    expect(router.state.location.pathname).toBe("/login");
    expect(logOut).toHaveBeenCalledOnce();
  });
});
