import { render } from "@testing-library/react";
import { vi } from "vitest";
import type { LifetimeSnapshotItem } from "@/api/generated";

const setOption = vi.fn();
const init = vi.fn(() => ({ setOption, resize: vi.fn(), dispose: vi.fn() }));
vi.mock("echarts/core", () => ({ init, use: vi.fn() }));
vi.mock("echarts/charts", () => ({ LineChart: {} }));
vi.mock("echarts/components", () => ({
  GridComponent: {},
  TooltipComponent: {},
  LegendComponent: {},
}));
vi.mock("echarts/renderers", () => ({ CanvasRenderer: {} }));

const { default: LongevityChart } = await import("./LongevityChart");

const snap = (year: number, median: string, pessimistic: string) =>
  ({
    year,
    target: "24000.00",
    horizon_months: 600,
    computed_at: "2026-11-01T10:00:00Z",
    median: { years: median, months: 0, beyond_horizon: false },
    pessimistic: { years: pessimistic, months: 0, beyond_horizon: false },
  }) as LifetimeSnapshotItem;

describe("LongevityChart", () => {
  it("draws the years oldest first with the median and pessimistic years as lines", () => {
    render(<LongevityChart snapshots={[snap(2026, "30.5", "21.0"), snap(2025, "28.0", "19.5")]} />);
    const option = setOption.mock.calls[0][0];
    expect(option.xAxis.data).toEqual(["2025", "2026"]);
    expect(option.series.map((s: { name: string; data: number[] }) => [s.name, s.data])).toEqual([
      ["Median", [28, 30.5]],
      ["Pessimistic", [19.5, 21]],
    ]);
    expect(option.tooltip.valueFormatter(30.5)).toBe("30,5 years");
  });
});
