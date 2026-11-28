import { render, screen } from "@testing-library/react";
import { Progress } from "./progress";

describe("Progress", () => {
  it("is a progress bar with its value and maximum", () => {
    render(<Progress aria-label="Withdrawn this year" value={14200} max={24000} />);

    const bar = screen.getByRole("progressbar", { name: "Withdrawn this year" });
    expect(bar).toHaveAttribute("aria-valuenow", "14200");
    expect(bar).toHaveAttribute("aria-valuemin", "0");
    expect(bar).toHaveAttribute("aria-valuemax", "24000");
  });

  it("fills the withdrawn share solid and the projected share hatched after it", () => {
    render(
      <Progress aria-label="Withdrawn this year" value={6000} projected={18000} max={24000} />,
    );

    const bar = screen.getByRole("progressbar");
    const done = bar.querySelector("[data-segment='value']") as HTMLElement;
    const projected = bar.querySelector("[data-segment='projected']") as HTMLElement;
    expect(done.style.width).toBe("25%");
    expect(projected.style.left).toBe("25%");
    expect(projected.style.width).toBe("50%");
  });

  it("has no projected segment when nothing more is projected", () => {
    render(<Progress aria-label="Withdrawn" value={24000} max={24000} />);

    const bar = screen.getByRole("progressbar");
    expect(bar.querySelector("[data-segment='projected']")).toBeNull();
    expect((bar.querySelector("[data-segment='value']") as HTMLElement).style.width).toBe("100%");
  });

  it("keeps the segments inside the track when the figures go past the maximum", () => {
    render(<Progress aria-label="Withdrawn" value={30000} projected={40000} max={24000} />);

    const bar = screen.getByRole("progressbar");
    expect((bar.querySelector("[data-segment='value']") as HTMLElement).style.width).toBe("100%");
    expect(bar.querySelector("[data-segment='projected']")).toBeNull();
  });

  it("draws no projected segment when the projection is below what is done", () => {
    render(<Progress aria-label="Withdrawn" value={12000} projected={6000} max={24000} />);

    expect(screen.getByRole("progressbar").querySelector("[data-segment='projected']")).toBeNull();
  });

  it("shows an empty track when the maximum is zero", () => {
    render(<Progress aria-label="Withdrawn" value={0} max={0} />);

    expect(
      (screen.getByRole("progressbar").querySelector("[data-segment='value']") as HTMLElement).style
        .width,
    ).toBe("0%");
  });
});
