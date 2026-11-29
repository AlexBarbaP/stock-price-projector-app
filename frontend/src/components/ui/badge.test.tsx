import { render, screen } from "@testing-library/react";
import { Badge } from "./badge";

describe("Badge", () => {
  it("shows its words", () => {
    render(<Badge>Manual</Badge>);

    expect(screen.getByText("Manual")).toBeVisible();
  });

  it("is a neutral outline badge by default", () => {
    render(<Badge>Buy</Badge>);

    const badge = screen.getByText("Buy");
    expect(badge).toHaveAttribute("data-variant", "outline");
    expect(badge).toHaveClass("bg-card", "border-border", "text-foreground");
  });

  it.each([
    ["secondary", "bg-secondary", "text-secondary-foreground"],
    ["info", "bg-status-info-subtle", "text-status-info-text"],
    ["success", "bg-status-success-subtle", "text-status-success-text"],
    ["warning", "bg-status-warning-subtle", "text-status-warning-text"],
    ["error", "bg-status-error-subtle", "text-status-error-text"],
  ] as const)("the %s variant uses its status tokens", (variant, fill, text) => {
    render(<Badge variant={variant}>Label</Badge>);

    const badge = screen.getByText("Label");
    expect(badge).toHaveAttribute("data-variant", variant);
    expect(badge).toHaveClass(fill, text);
  });

  it("uses no raw palette colour (the old solid destructive badge used text-white)", () => {
    render(<Badge variant="error">Unreadable</Badge>);

    expect(screen.getByText("Unreadable").className).not.toMatch(
      /(^|\s)(text|bg|border)-(white|black)|-(red|amber)-\d/,
    );
  });

  it("is 22px high with the small radius and tabular numerals", () => {
    render(<Badge variant="info">2 new</Badge>);

    expect(screen.getByText("2 new")).toHaveClass("h-[22px]", "rounded-sm", "tnum");
  });

  it("is a 28px pill with 13px text in the chip size (the count chips of a card head)", () => {
    render(
      <Badge variant="info" size="chip">
        41 new
      </Badge>,
    );

    expect(screen.getByText("41 new")).toHaveClass("h-7", "rounded-full", "text-[13px]", "tnum");
  });
});
