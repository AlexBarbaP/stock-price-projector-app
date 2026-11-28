import { fireEvent, render, screen } from "@testing-library/react";
import { vi } from "vitest";

const setOption = vi.fn();
const dispatchAction = vi.fn();
const resize = vi.fn();
const init = vi.fn(() => ({ setOption, dispatchAction, resize, dispose: vi.fn() }));
vi.mock("echarts/core", () => ({ init, use: vi.fn(), registerTheme: vi.fn() }));
vi.mock("echarts/charts", () => ({ LineChart: {}, BarChart: {} }));
vi.mock("echarts/components", () => ({
  DataZoomComponent: {},
  GridComponent: {},
  LegendComponent: {},
  MarkLineComponent: {},
  TooltipComponent: {},
}));
vi.mock("echarts/renderers", () => ({ SVGRenderer: {} }));

const { default: PriceChart } = await import("./PriceChart");

const dates = Array.from({ length: 15 * 365 }, (_, i) =>
  new Date(Date.UTC(2011, 0, 1 + i)).toISOString().slice(0, 10),
);
const closes = dates.map((_, i) => String(50 + i / 100));

describe("PriceChart", () => {
  it("renders as SVG on the shared theme with slider and inside zoom, one series, no per-point DOM", () => {
    const { container } = render(<PriceChart dates={dates} closes={closes} name="Fund" />);
    expect(init).toHaveBeenCalledWith(expect.anything(), "etfPlanner", { renderer: "svg" });
    const option = setOption.mock.calls[0][0];
    expect(option.yAxis.axisLabel.formatter(3940).replaceAll("\u00a0", " ")).toBe("€ 3.940,00");
    expect(option.dataZoom.map((z: { type: string }) => z.type)).toEqual(["inside", "slider"]);
    expect(option.series).toHaveLength(1);
    expect(option.series[0].data).toHaveLength(dates.length);
    expect(container.querySelectorAll("*").length).toBeLessThan(30);
  });

  it("draws the price line in the chart-price token", () => {
    document.documentElement.style.setProperty("--chart-price", "#123456");
    render(<PriceChart dates={dates} closes={closes} name="Fund" />);
    const option = setOption.mock.calls[setOption.mock.calls.length - 1][0];
    expect(option.series[0].lineStyle.color).toBe("#123456");
    expect(option.series[0].itemStyle.color).toBe("#123456");
    document.documentElement.removeAttribute("style");
  });

  it("zooms with the 1Y, 5Y and Max presets", () => {
    render(<PriceChart dates={dates} closes={closes} name="Fund" />);
    const last = dates.at(-1);
    fireEvent.click(screen.getByRole("button", { name: "1Y" }));
    expect(dispatchAction).toHaveBeenLastCalledWith({
      type: "dataZoom",
      startValue: `${Number(last?.slice(0, 4)) - 1}${last?.slice(4)}`,
      endValue: last,
    });
    fireEvent.click(screen.getByRole("button", { name: "5Y" }));
    expect(dispatchAction.mock.lastCall?.[0].startValue.slice(0, 4)).toBe(
      String(Number(last?.slice(0, 4)) - 5),
    );
    fireEvent.click(screen.getByRole("button", { name: "Max" }));
    expect(dispatchAction.mock.lastCall?.[0].startValue).toBe(dates[0]);
  });

  it("marks the selected range preset", () => {
    render(<PriceChart dates={dates} closes={closes} name="Fund" />);
    expect(screen.getByRole("button", { name: "Max" })).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(screen.getByRole("button", { name: "1Y" }));
    expect(screen.getByRole("button", { name: "1Y" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Max" })).toHaveAttribute("aria-pressed", "false");
  });

  it("offers a table alternative behind a toggle with a fixed label", () => {
    render(<PriceChart dates={dates} closes={closes} name="Fund" />);
    const toggle = screen.getByRole("button", { name: "Table view" });
    expect(toggle).toHaveAttribute("aria-pressed", "false");
    fireEvent.click(toggle);
    expect(screen.getByRole("button", { name: "Table view" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    expect(screen.getByRole("table")).toBeVisible();
  });

  it("pages the table back through the whole history, newest first", () => {
    render(<PriceChart dates={dates} closes={closes} name="Fund" />);
    fireEvent.click(screen.getByRole("button", { name: "Table view" }));
    expect(screen.getAllByRole("row")).toHaveLength(31);
    fireEvent.click(screen.getByRole("button", { name: "Show more" }));
    expect(screen.getAllByRole("row")).toHaveLength(61);
  });

  it("redraws the chart when it is shown again after the table", () => {
    render(<PriceChart dates={dates} closes={closes} name="Fund" />);
    fireEvent.click(screen.getByRole("button", { name: "Table view" }));
    resize.mockClear();
    fireEvent.click(screen.getByRole("button", { name: "Table view" }));
    expect(resize).toHaveBeenCalled();
  });
});
