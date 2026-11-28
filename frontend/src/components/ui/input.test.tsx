import { fireEvent, render, screen } from "@testing-library/react";
import { Input } from "./input";

describe("Input", () => {
  it("is a text box that reports what the owner types", () => {
    const onChange = vi.fn();
    render(<Input aria-label="Name" onChange={onChange} />);

    fireEvent.change(screen.getByRole("textbox", { name: "Name" }), {
      target: { value: "VWRL" },
    });

    expect(onChange).toHaveBeenCalledOnce();
    expect(screen.getByRole("textbox", { name: "Name" })).toHaveValue("VWRL");
  });

  it("shows a prefix and a suffix beside the value, never inside it", () => {
    render(<Input aria-label="Limit price" prefix="€" suffix="per share" defaultValue="98,40" />);

    const input = screen.getByRole("textbox", { name: "Limit price" });
    expect(input).toHaveValue("98,40");
    expect(screen.getByText("€")).toBeVisible();
    expect(screen.getByText("per share")).toBeVisible();
    expect(screen.getByText("€")).toHaveAttribute("aria-hidden", "true");
  });

  it("right-aligns a number with tabular numerals", () => {
    render(<Input aria-label="Shares" numeric />);

    expect(screen.getByRole("textbox", { name: "Shares" })).toHaveClass("text-right", "tnum");
  });

  it("shows a disabled field on the muted fill, not faded", () => {
    render(<Input aria-label="Amount" disabled defaultValue="€ 4.920,00" />);

    const input = screen.getByRole("textbox", { name: "Amount" });
    expect(input).toBeDisabled();
    expect(input).toHaveClass("disabled:bg-muted", "disabled:text-muted-foreground");
    expect(input.className).not.toMatch(/opacity/);
  });

  it("marks an invalid field with the destructive border", () => {
    render(<Input aria-label="Password" aria-invalid />);

    expect(screen.getByRole("textbox", { name: "Password" })).toHaveClass(
      "aria-invalid:border-destructive",
    );
  });
});
