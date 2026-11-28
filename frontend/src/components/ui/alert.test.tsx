import { render, screen } from "@testing-library/react";
import { Alert } from "./alert";
import { Button } from "./button";

describe("Alert", () => {
  it("says the issue with a title and a body", () => {
    render(
      <Alert tone="warning" title="Prices are stale">
        The provider failed; values use the prices from 20 nov.
      </Alert>,
    );

    const alert = screen.getByRole("status");
    expect(alert).toHaveTextContent("Prices are stale");
    expect(alert).toHaveTextContent("The provider failed; values use the prices from 20 nov.");
  });

  it("announces an error that blocks progress as an alert", () => {
    render(<Alert tone="error">2 rows are unreadable.</Alert>);

    expect(screen.getByRole("alert")).toHaveTextContent("2 rows are unreadable.");
  });

  it.each([
    ["info", "bg-status-info-subtle", "border-status-info-border", "text-status-info-text"],
    [
      "warning",
      "bg-status-warning-subtle",
      "border-status-warning-border",
      "text-status-warning-text",
    ],
    ["error", "bg-status-error-subtle", "border-status-error-border", "text-status-error-text"],
    [
      "success",
      "bg-status-success-subtle",
      "border-status-success-border",
      "text-status-success-text",
    ],
  ] as const)("uses the %s status tokens and an icon", (tone, fill, border, text) => {
    const { container } = render(<Alert tone={tone}>Message</Alert>);

    const alert = container.firstElementChild;
    expect(alert).toHaveAttribute("data-tone", tone);
    expect(alert).toHaveClass(fill, border, text);
    expect(alert?.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  });

  it("puts one optional action on the right", () => {
    render(
      <Alert tone="info" action={<Button variant="link">Go to Settings</Button>}>
        Set a yearly target to get a plan.
      </Alert>,
    );

    expect(screen.getByRole("button", { name: "Go to Settings" })).toBeVisible();
  });
});
