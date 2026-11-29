import { render, screen, within } from "@testing-library/react";
import { KpiTile } from "./KpiTile";

describe("KpiTile", () => {
  it("is a card region named by its label, with the value and the sub line", () => {
    render(
      <KpiTile
        label="Portfolio value"
        value="€ 182.410,37"
        sub={<span className="text-gain">+€ 412,00 today</span>}
      />,
    );

    const tile = screen.getByRole("region", { name: "Portfolio value" });
    expect(within(tile).getByText("€ 182.410,37")).toBeVisible();
    expect(within(tile).getByText("+€ 412,00 today")).toBeVisible();
  });

  it("labels the tile with an h2 by default and an h3 when asked", () => {
    const { rerender } = render(<KpiTile label="Withdrawn" value="€ 1,00" />);
    expect(screen.getByRole("heading", { level: 2, name: "Withdrawn" })).toBeVisible();

    rerender(<KpiTile label="Withdrawn" value="€ 1,00" headingLevel={3} />);
    expect(screen.getByRole("heading", { level: 3, name: "Withdrawn" })).toBeVisible();
  });

  it("shows the value in the kpi style with tabular numerals", () => {
    render(<KpiTile label="Portfolio value" value="€ 182.410,37" />);

    expect(screen.getByText("€ 182.410,37")).toHaveClass("text-kpi", "tnum");
  });

  it("shows the sub line in tabular numerals too", () => {
    render(<KpiTile label="Withdrawn" value="€ 14.200,00" sub="of € 24.000,00" />);

    expect(screen.getByText("of € 24.000,00")).toHaveClass("tnum");
  });

  it("has a slot on the right of the label for a badge or the year", () => {
    render(<KpiTile label="Withdrawn" value="€ 14.200,00" labelSlot={<span>2026</span>} />);

    const tile = screen.getByRole("region", { name: "Withdrawn" });
    expect(within(tile).getByText("2026")).toBeVisible();
  });

  it("takes extra content under the figures (a progress bar or an action)", () => {
    render(
      <KpiTile label="This month" value="€ 2.000,00">
        <button type="button">Record sale</button>
      </KpiTile>,
    );

    expect(screen.getByRole("button", { name: "Record sale" })).toBeVisible();
  });

  it("shows a skeleton in the value's place while loading, and marks itself busy", () => {
    render(<KpiTile label="Portfolio value" value={undefined} loading />);

    const tile = screen.getByRole("region", { name: "Portfolio value" });
    expect(tile).toHaveAttribute("aria-busy", "true");
    expect(tile.querySelector("[data-slot='skeleton']")).not.toBeNull();
  });

  it("is a plain figure on its section's own surface, with a mark before its label, when variant is figure", () => {
    render(
      <KpiTile
        variant="figure"
        label="Net invested"
        labelIcon={<svg data-testid="mark" />}
        value="€ 84.664,65"
        sub="Buys minus sales, fees included"
        headingLevel={3}
      />,
    );

    const tile = screen.getByRole("region", { name: "Net invested" });
    expect(tile).not.toHaveClass("border", "shadow-sm", "bg-card");
    expect(within(tile).getByTestId("mark")).toBeVisible();
    expect(screen.getByText("€ 84.664,65")).toHaveClass("text-[24px]", "tnum");
    expect(screen.getByText("€ 84.664,65")).not.toHaveClass("text-kpi");
    expect(within(tile).getByText("Buys minus sales, fees included")).toBeVisible();
  });
});
