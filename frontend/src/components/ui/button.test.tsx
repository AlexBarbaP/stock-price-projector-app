import { fireEvent, render, screen } from "@testing-library/react";
import { Button } from "./button";

describe("Button", () => {
  it("is a button that runs its action", () => {
    const onClick = vi.fn();
    render(<Button onClick={onClick}>Record sale</Button>);

    fireEvent.click(screen.getByRole("button", { name: "Record sale" }));

    expect(onClick).toHaveBeenCalledOnce();
  });

  it.each(["default", "outline", "secondary", "ghost", "destructive", "link"] as const)(
    "renders the %s variant",
    (variant) => {
      render(<Button variant={variant}>Save</Button>);

      expect(screen.getByRole("button", { name: "Save" })).toHaveAttribute("data-variant", variant);
    },
  );

  it("uses the design's colours: destructive on the destructive token, outline on the input border", () => {
    render(
      <>
        <Button variant="destructive">Delete transaction</Button>
        <Button variant="outline">Import CSV</Button>
      </>,
    );

    expect(screen.getByRole("button", { name: "Delete transaction" })).toHaveClass(
      "bg-destructive",
      "text-destructive-foreground",
    );
    expect(screen.getByRole("button", { name: "Import CSV" })).toHaveClass(
      "border-input",
      "bg-card",
    );
  });

  it.each([
    ["default", "h-control-height"],
    ["sm", "h-control-height-sm"],
    ["icon", "size-8"],
  ] as const)("has the %s size", (size, height) => {
    render(
      <Button size={size} aria-label="Edit">
        x
      </Button>,
    );

    const button = screen.getByRole("button", { name: "Edit" });
    expect(button).toHaveAttribute("data-size", size);
    expect(button).toHaveClass(height);
  });

  it("is disabled with a not-allowed cursor and does not run its action", () => {
    const onClick = vi.fn();
    render(
      <Button disabled onClick={onClick}>
        Continue
      </Button>,
    );

    const button = screen.getByRole("button", { name: "Continue" });
    fireEvent.click(button);
    expect(button).toBeDisabled();
    expect(button).toHaveClass("disabled:cursor-not-allowed");
    expect(onClick).not.toHaveBeenCalled();
  });

  it("renders its child as the element when asChild is set (a link styled as a button)", () => {
    render(
      <Button asChild variant="link">
        <a href="/settings">Edit rates in Settings</a>
      </Button>,
    );

    expect(screen.getByRole("link", { name: "Edit rates in Settings" })).toHaveAttribute(
      "data-variant",
      "link",
    );
  });
});
