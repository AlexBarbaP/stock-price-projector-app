import { fireEvent, render, screen } from "@testing-library/react";
import { Switch } from "./switch";

describe("Switch", () => {
  it("is a switch that turns on when clicked", () => {
    const onCheckedChange = vi.fn();
    render(<Switch aria-label="Notify me" onCheckedChange={onCheckedChange} />);

    const control = screen.getByRole("switch", { name: "Notify me" });
    expect(control).toHaveAttribute("aria-checked", "false");
    fireEvent.click(control);

    expect(onCheckedChange).toHaveBeenCalledWith(true);
    expect(control).toHaveAttribute("aria-checked", "true");
  });

  it("is a focusable native button (the browser turns Space and Enter into a click)", () => {
    render(<Switch aria-label="Notify me" />);

    const control = screen.getByRole("switch", { name: "Notify me" });
    control.focus();
    expect(control).toHaveFocus();
    expect(control.tagName).toBe("BUTTON");
    expect(control).toHaveAttribute("type", "button");
  });

  it("does not change when disabled", () => {
    const onCheckedChange = vi.fn();
    render(<Switch aria-label="Notify me" disabled onCheckedChange={onCheckedChange} />);

    fireEvent.click(screen.getByRole("switch", { name: "Notify me" }));

    expect(onCheckedChange).not.toHaveBeenCalled();
  });

  it("is on the primary fill when on and the input fill when off", () => {
    render(<Switch aria-label="Notify me" />);

    expect(screen.getByRole("switch")).toHaveClass(
      "data-[state=checked]:bg-primary",
      "data-[state=unchecked]:bg-input",
    );
  });
});
