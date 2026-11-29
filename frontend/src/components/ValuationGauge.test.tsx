import { render, screen } from "@testing-library/react";
import { ThresholdsGauge, ValuationGauge } from "./ValuationGauge";

const thresholds = { lower: -33, upper: 33 };

describe("ValuationGauge", () => {
  it("is a meter from −100 to +100 at the score, with the score and label in words", () => {
    render(<ValuationGauge score={47} label="overpriced" thresholds={thresholds} period="3Y" />);

    const meter = screen.getByRole("meter");
    expect(meter).toHaveAttribute("aria-valuemin", "-100");
    expect(meter).toHaveAttribute("aria-valuemax", "100");
    expect(meter).toHaveAttribute("aria-valuenow", "47");
    expect(meter).toHaveAttribute("aria-valuetext", "+47, overpriced");
  });

  it("shows the title with the period, the badge and the score in the kpi style", () => {
    render(<ValuationGauge score={47} label="overpriced" thresholds={thresholds} period="3Y" />);

    expect(screen.getByText("Valuation score · 3Y")).toBeVisible();
    expect(screen.getByText("Overpriced").closest("[data-label]")).toHaveAttribute(
      "data-solid",
      "true",
    );
    expect(screen.getByText("+47", { selector: "[data-kpi]" })).toHaveClass("text-kpi", "tnum");
  });

  it("fills only an Overpriced badge solid; the other labels keep the subtle badge", () => {
    render(<ValuationGauge score={0} label="on_price" thresholds={thresholds} period="3Y" />);

    expect(screen.getByText("On price").closest("[data-label]")).not.toHaveAttribute("data-solid");
  });

  it("has three zones sized by the thresholds, the one holding the score filled solid", () => {
    render(
      <ValuationGauge
        score={-60}
        label="underpriced"
        thresholds={{ lower: -20, upper: 50 }}
        period="1Y"
      />,
    );

    const zones = screen.getByRole("meter").querySelectorAll("[data-zone]");
    expect([...zones].map((z) => z.getAttribute("data-zone"))).toEqual([
      "underpriced",
      "on_price",
      "overpriced",
    ]);
    expect([...zones].map((z) => z.getAttribute("data-active"))).toEqual(["true", null, null]);
    const track = zones[0].parentElement as HTMLElement;
    expect(track.style.gridTemplateColumns).toBe("80fr 70fr 50fr");
  });

  it("puts the marker at the score's place on the scale", () => {
    render(<ValuationGauge score={50} label="overpriced" thresholds={thresholds} period="3Y" />);

    const marker = screen.getByRole("meter").querySelector("[data-marker]") as HTMLElement;
    expect(marker.style.left).toBe("75%");
  });

  it("labels the scale with −100, the thresholds, 0, +100 and the end words", () => {
    render(<ValuationGauge score={0} label="on_price" thresholds={thresholds} period="3Y" />);

    for (const tick of ["−100", "−33", "0", "+33", "+100"]) {
      expect(screen.getByText(tick, { selector: "[data-tick]" })).toBeInTheDocument();
    }
    expect(screen.getByText("Very cheap")).toBeVisible();
    expect(screen.getByText("Very expensive")).toBeVisible();
  });

  it("shows no marker and says so when there is no score", () => {
    render(<ValuationGauge score={null} label={null} thresholds={thresholds} period="3Y" />);

    const meter = screen.getByRole("meter");
    expect(meter).toHaveAttribute("aria-valuetext", "No score");
    expect(meter.querySelector("[data-marker]")).toBeNull();
    expect(meter.querySelectorAll("[data-active]")).toHaveLength(0);
  });
});

describe("ThresholdsGauge", () => {
  it("draws the three bands sized by the thresholds with the scale and a badge per band", () => {
    const { container } = render(<ThresholdsGauge thresholds={{ lower: -20, upper: 50 }} />);

    const zones = container.querySelectorAll("[data-zone]");
    expect([...zones].map((z) => z.getAttribute("data-zone"))).toEqual([
      "underpriced",
      "on_price",
      "overpriced",
    ]);
    expect((zones[0].parentElement as HTMLElement).style.gridTemplateColumns).toBe(
      "80fr 70fr 50fr",
    );
    expect([...container.querySelectorAll("[data-tick]")].map((t) => t.textContent)).toEqual([
      "\u2212100",
      "\u221220",
      "+50",
      "+100",
    ]);
    expect([...container.querySelectorAll("[data-label]")].map((b) => b.textContent)).toEqual([
      "Underpriced",
      "On price",
      "Overpriced",
    ]);
  });

  it("is hidden from screen readers: the threshold fields carry the values", () => {
    const { container } = render(<ThresholdsGauge thresholds={thresholds} />);

    expect(container.firstElementChild).toHaveAttribute("aria-hidden", "true");
    expect(screen.queryByRole("meter")).toBeNull();
  });
});
