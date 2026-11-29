import { render } from "@testing-library/react";
import { vi } from "vitest";
import type { BaselineYearResponse } from "@/api/generated";
import { setOption } from "@/test/echartsMock";

vi.mock("echarts/core", async () => (await import("@/test/echartsMock")).echartsCore);
vi.mock("echarts/charts", async () => (await import("@/test/echartsMock")).echartsCharts);
vi.mock("echarts/components", async () => (await import("@/test/echartsMock")).echartsComponents);
vi.mock("echarts/renderers", async () => (await import("@/test/echartsMock")).echartsRenderers);

const { default: BaselineChart } = await import("./BaselineChart");

const year = (y: number, difference: string | null, last = 12) =>
  ({
    year: y,
    first_month: 1,
    last_month: last,
    symbols: [],
    totals: {
      compared_symbol_ids: [],
      actual_proceeds: difference === null ? null : "5000.00",
      baseline_proceeds: difference === null ? null : "4800.00",
      difference,
      difference_percent: null,
    },
  }) as BaselineYearResponse;

const lastOption = () => setOption.mock.calls[setOption.mock.calls.length - 1][0];
const plain = (text: string) => text.replaceAll("\u00a0", " ");

describe("BaselineChart", () => {
  it("draws one difference bar per year, oldest first, as the API's totals", () => {
    render(
      <BaselineChart currentYear={2026} years={[year(2026, "118.70", 11), year(2025, "412.00")]} />,
    );
    const option = lastOption();
    expect(option.series).toHaveLength(1);
    expect(option.series[0].type).toBe("bar");
    expect(option.series[0].data.map((d: { value: number }) => d.value)).toEqual([412, 118.7]);
    expect(option.legend).toBeUndefined();
  });

  it("labels the axis years, adding the months of the year in progress", () => {
    render(
      <BaselineChart currentYear={2026} years={[year(2026, "118.70", 11), year(2025, "412.00")]} />,
    );
    expect(lastOption().xAxis.data).toEqual(["2025", "2026 (Jan–Nov)"]);
  });

  it("labels a one-month year in progress by its month alone", () => {
    const one = { ...year(2026, "118.70", 11), first_month: 11 };
    render(<BaselineChart currentYear={2026} years={[one]} />);
    expect(lastOption().xAxis.data).toEqual(["2026 (Nov)"]);
  });

  it("hatches only the year in progress", () => {
    render(
      <BaselineChart currentYear={2026} years={[year(2026, "118.70", 11), year(2025, "412.00")]} />,
    );
    const [full, partial] = lastOption().series[0].data;
    expect(full.itemStyle.decal).toBeUndefined();
    expect(partial.itemStyle.decal).toBeDefined();
  });

  it("hatches the plan year even in December, and not an earlier year that stops short", () => {
    render(
      <BaselineChart
        currentYear={2026}
        years={[year(2026, "118.70", 12), year(2025, "412.00", 10)]}
      />,
    );
    const option = lastOption();
    expect(option.xAxis.data).toEqual(["2025", "2026 (Jan–Dec)"]);
    const [earlier, current] = option.series[0].data;
    expect(earlier.itemStyle.decal).toBeUndefined();
    expect(current.itemStyle.decal).toBeDefined();
  });

  it("writes each value above its bar as a signed amount, and the axis in euros", () => {
    render(
      <BaselineChart currentYear={2026} years={[year(2025, "412.00"), year(2024, "-87.15")]} />,
    );
    const option = lastOption();
    const label = (i: number) => plain(option.series[0].label.formatter({ dataIndex: i }));
    expect(label(0)).toBe("−€ 87,15");
    expect(label(1)).toBe("+€ 412,00");
    expect(plain(option.yAxis.axisLabel.formatter(250))).toBe("€ 250");
    expect(plain(option.tooltip.valueFormatter(412))).toBe("+€ 412,00");
  });

  it("draws no bar for a year with no comparison", () => {
    render(<BaselineChart currentYear={2026} years={[year(2025, "412.00"), year(2023, null)]} />);
    const option = lastOption();
    expect(option.xAxis.data).toEqual(["2023", "2025"]);
    expect(option.series[0].data.map((d: { value: number | null }) => d.value)).toEqual([
      null,
      412,
    ]);
    expect(option.series[0].label.formatter({ dataIndex: 0 })).toBe("");
  });
});
