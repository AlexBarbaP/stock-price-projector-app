import { render } from "@testing-library/react";
import { vi } from "vitest";

const setOption = vi.fn();
const init = vi.fn(() => ({ setOption, resize: vi.fn(), dispose: vi.fn() }));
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

const { default: ProjectionChart } = await import("./ProjectionChart");

const band = (model: "trend_channel" | "monte_carlo" | null) => ({
  model,
  start_date: "2026-11-20",
  end_date: "2027-02-22",
  start_price: "98.3100",
  low: "92.1000",
  fair: "98.5000",
  high: "104.8000",
});
const names = { trend_channel: "Trend", monte_carlo: "Monte Carlo" };
const history = [{ date: "2026-11-20", close: "98.3100" }];

const seriesNames = () =>
  (setOption.mock.calls.at(-1)?.[0].series as { name: string }[]).map((s) => s.name);

describe("ProjectionChart", () => {
  it("draws price, the target source band and each visible model band as SVG on the shared theme", () => {
    render(
      <ProjectionChart
        history={history}
        bands={[band(null), band("trend_channel"), band("monte_carlo")]}
        hidden={["monte_carlo"]}
        modelNames={names}
      />,
    );
    expect(init).toHaveBeenCalledWith(expect.anything(), "etfPlanner", { renderer: "svg" });
    const drawn = seriesNames();
    expect(drawn).toContain("Price");
    expect(drawn).toContain("Target source fair");
    expect(drawn).toContain("Trend range");
    expect(drawn.some((n) => n.startsWith("Monte Carlo"))).toBe(false);
  });

  it("marks today, the last price date, on the price line", () => {
    render(
      <ProjectionChart history={history} bands={[band(null)]} hidden={[]} modelNames={names} />,
    );
    const price = (
      setOption.mock.calls.at(-1)?.[0].series as {
        name: string;
        markLine?: { data: { xAxis: string }[] };
      }[]
    ).find((s) => s.name === "Price");
    expect(price?.markLine?.data).toEqual([expect.objectContaining({ xAxis: "2026-11-20" })]);
  });

  it("fills the target source band at 0.20 and a model band at 0.08", () => {
    render(
      <ProjectionChart
        history={history}
        bands={[band(null), band("trend_channel")]}
        hidden={[]}
        modelNames={names}
      />,
    );
    const series = setOption.mock.calls.at(-1)?.[0].series as {
      name: string;
      areaStyle?: { opacity: number };
    }[];
    const opacity = (n: string) => series.find((s) => s.name === n)?.areaStyle?.opacity;
    expect(opacity("Target source range")).toBe(0.2);
    expect(opacity("Trend range")).toBe(0.08);
  });
});
