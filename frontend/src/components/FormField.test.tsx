import { render, screen } from "@testing-library/react";
import { Field, FormField } from "./FormField";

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

  it("shows the error instead of the help line while the field is invalid", () => {
    render(<FormField label="Yearly target" hint="A soft target." error="Enter € 0,00 or more." />);

    expect(screen.queryByText("A soft target.")).toBeNull();
    expect(screen.getByRole("textbox", { name: "Yearly target" })).toHaveAccessibleDescription(
      "Enter € 0,00 or more.",
    );
  });

  it("labels any control through Field and marks it invalid with its error", () => {
    render(
      <Field label="Symbol" error="Choose a symbol.">
        {(control) => <button type="button" {...control} />}
      </Field>,
    );

    const control = screen.getByRole("button", { name: "Symbol" });
    expect(control).toHaveAttribute("aria-invalid", "true");
    expect(control).toHaveAccessibleDescription("Choose a symbol.");
  });

  it("describes any control in Field with its help line", () => {
    render(
      <Field label="Dividends count toward the target" hint="Dividends count as withdrawn.">
        {(control) => <button type="button" role="switch" aria-checked="false" {...control} />}
      </Field>,
    );

    expect(
      screen.getByRole("switch", { name: "Dividends count toward the target" }),
    ).toHaveAccessibleDescription("Dividends count as withdrawn.");
  });

  it("passes a prefix and number alignment to the input", () => {
    render(<FormField label="Limit price" prefix="€" numeric />);

    expect(screen.getByText("€")).toBeVisible();
    expect(screen.getByRole("textbox", { name: "Limit price" })).toHaveClass("text-right");
  });
});
