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
  MarkAreaComponent: {},
  MarkLineComponent: {},
  TooltipComponent: {},
}));
vi.mock("echarts/renderers", () => ({ SVGRenderer: {} }));

const { default: PerformanceChart } = await import("./PerformanceChart");

const points = [
  {
    date: "2026-01-01",
    value: "1000.00",
    net_invested: "900.00",
    difference: "100.00",
    difference_pct: "11.11",
    carried_forward: false,
  },
  {
    date: "2026-01-02",
    value: "800.00",
    net_invested: "0.00",
    difference: "800.00",
    difference_pct: null,
    carried_forward: false,
  },
];

describe("PerformanceChart", () => {
  it("draws two series as SVG on the shared theme with a zoom slider and the API values in the tooltip", () => {
    render(<PerformanceChart points={points} />);
    expect(init).toHaveBeenCalledWith(expect.anything(), "etfPlanner", { renderer: "svg" });
    const option = setOption.mock.calls[0][0];
    expect(option.yAxis.axisLabel.formatter(3940).replaceAll("\u00a0", " ")).toBe("€ 3.940");
    expect(option.series.map((s: { name: string }) => s.name)).toEqual([
      "Portfolio value",
      "Net invested",
    ]);
    expect(option.dataZoom.map((z: { type: string }) => z.type)).toEqual(["inside", "slider"]);
    const text = option.tooltip.formatter({ dataIndex: 0 }).replace(/\u00a0/g, " ");
    expect(text).toContain("€ 1.000,00");
    expect(text).toContain("€ 900,00");
    expect(text).toContain("+€ 100,00");
    expect(text).toContain("+11,1%");
    expect(option.tooltip.formatter([{ dataIndex: 1 }])).not.toContain("%");
  });
});
