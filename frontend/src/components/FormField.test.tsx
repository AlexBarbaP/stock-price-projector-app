import { render, screen } from "@testing-library/react";
import { FormField } from "./FormField";

describe("FormField", () => {
  it("labels the input above it in 13px medium text", () => {
    render(<FormField label="Shares" />);

    const input = screen.getByRole("textbox", { name: "Shares" });
    expect(input).toBeVisible();
    expect(screen.getByText("Shares")).toHaveClass("text-[13px]", "font-medium");
  });

  it("describes the input with its help line", () => {
    render(<FormField label="Password" hint="Use at least 12 characters." />);

    expect(screen.getByRole("textbox", { name: "Password" })).toHaveAccessibleDescription(
      "Use at least 12 characters.",
    );
  });

  it("shows an error with the alert icon in the error text colour and marks the input invalid", () => {
    render(<FormField label="Shares" error="You hold 40 shares; you can't sell 55." />);

    const input = screen.getByRole("textbox", { name: "Shares" });
    expect(input).toBeInvalid();
    expect(input).toHaveAccessibleDescription("You hold 40 shares; you can't sell 55.");
    const error = screen.getByText("You hold 40 shares; you can't sell 55.").closest("p");
    expect(error).toHaveClass("text-status-error-text");
    expect(error?.querySelector("svg")).toHaveAttribute("aria-hidden", "true");
  });

  it("passes a prefix and number alignment to the input", () => {
    render(<FormField label="Limit price" prefix="€" numeric />);

    expect(screen.getByText("€")).toBeVisible();
    expect(screen.getByRole("textbox", { name: "Limit price" })).toHaveClass("text-right");
  });
});
