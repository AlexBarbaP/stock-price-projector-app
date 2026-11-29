import { render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { init, setOption } from "@/test/echartsMock";

vi.mock("echarts/core", async () => (await import("@/test/echartsMock")).echartsCore);
vi.mock("echarts/charts", async () => (await import("@/test/echartsMock")).echartsCharts);
vi.mock("echarts/components", async () => (await import("@/test/echartsMock")).echartsComponents);
vi.mock("echarts/renderers", async () => (await import("@/test/echartsMock")).echartsRenderers);

const { default: PerformanceChart, periodStart } = await import("./PerformanceChart");

const point = (date: string, value: string, net: string, diff: string, pct: string | null) => ({
  date,
  value,
  net_invested: net,
  difference: diff,
  difference_pct: pct,
  carried_forward: false,
});

const points = [
  point("2025-08-01", "800.00", "900.00", "-100.00", "-11.11"),
  point("2026-01-01", "1000.00", "900.00", "100.00", "11.11"),
  point("2026-06-15", "1300.00", "900.00", "400.00", "44.44"),
  point("2026-11-21", "1250.00", "1000.00", "250.00", "25.00"),
];

const nbsp = (text: string) => text.replace(/\u00a0/g, " ");

function drawn(period: "6M" | "1Y" | "3Y" | "max" = "max") {
  setOption.mockClear();
  render(<PerformanceChart points={points} period={period} zoomKey={0} />);
  return setOption.mock.calls[0][0];
}

type Series = {
  name: string;
  step?: string;
  stack?: string;
  data: [number, number][];
  lineStyle: { width: number; color?: string; type?: string; opacity?: number };
  areaStyle?: { color: string; opacity: number };
  sampling?: string;
  markLine?: { data: unknown[][] };
};
const seriesNamed = (option: { series: Series[] }, name: string) => {
  const found = option.series.find((s) => s.name === name);
  if (!found) throw new Error(`no series ${name}`);
  return found;
};

describe("PerformanceChart", () => {
  beforeEach(() => {
    document.documentElement.style.setProperty("--chart-1", "#1f6fb2");
    document.documentElement.style.setProperty("--foreground", "#17212b");
    document.documentElement.style.setProperty("--gain", "#157a3e");
    document.documentElement.style.setProperty("--loss", "#b1361e");
  });

  it("draws on the shared theme as SVG with the value line in chart-1 and the net invested line stepped and solid in foreground", () => {
    const option = drawn();
    expect(init).toHaveBeenCalledWith(expect.anything(), "etfPlanner", { renderer: "svg" });
    const value = seriesNamed(option, "Portfolio value");
    expect(value.lineStyle).toMatchObject({ width: 2.25, color: "#1f6fb2" });
    expect(value.sampling).toBeUndefined();
    const net = seriesNamed(option, "Net invested");
    expect(net.step).toBe("end");
    expect(net.lineStyle).toMatchObject({ width: 1.75, color: "#17212b" });
    expect(net.lineStyle.type).toBeUndefined();
    expect(net.sampling).toBeUndefined();
    expect(value.data[3]).toEqual([Date.UTC(2026, 10, 21), 1250]);
    expect(net.data[0]).toEqual([Date.UTC(2025, 7, 1), 900]);
  });

  it("fills the gap in green where the value is above net invested and red where it is below, from the API's difference", () => {
    const option = drawn();
    const gain = seriesNamed(option, "Gain");
    const loss = seriesNamed(option, "Loss");
    expect(gain.areaStyle).toMatchObject({ color: "#157a3e", opacity: 0.16 });
    expect(loss.areaStyle).toMatchObject({ color: "#b1361e", opacity: 0.16 });
    expect(gain.data.map((d) => d[1])).toEqual([0, 100, 400, 250]);
    expect(loss.data.map((d) => d[1])).toEqual([100, 0, 0, 0]);
    // The band sits on whichever line is lower that day.
    const base = seriesNamed(option, "Lower line");
    expect(base.data.map((d) => d[1])).toEqual([800, 900, 900, 1000]);
    expect([base.stack, gain.stack, loss.stack]).toEqual(["gap", "gap", "gap"]);
  });

  it("steps the fill like the Net invested line, so it follows the corner on a buy or sell day", () => {
    const option = drawn();
    for (const name of ["Lower line", "Gain", "Loss"]) {
      expect(seriesNamed(option, name).step, name).toBe("end");
    }
  });

  it("starts the y axis at zero in whole euros and labels the x axis by month with the year on January, not ISO dates", () => {
    const option = drawn();
    expect(option.yAxis.min).toBe(0);
    expect(nbsp(option.yAxis.axisLabel.formatter(120000))).toBe("€ 120.000");
    expect(option.xAxis.type).toBe("time");
    const { formatter } = option.xAxis.axisLabel;
    expect(formatter(Date.UTC(2026, 0, 1), 1)).toBe("jan 2026");
    expect(formatter(Date.UTC(2026, 1, 1), 1)).not.toMatch(/\d{4}-\d{2}/);
    expect(option.useUTC).toBe(true);
  });

  it("zooms to the period: Max is the whole series, 6M the last six months", () => {
    expect(drawn("max").dataZoom[1]).toMatchObject({
      startValue: Date.UTC(2025, 7, 1),
      endValue: Date.UTC(2026, 10, 21),
    });
    const sixMonths = drawn("6M");
    expect(sixMonths.dataZoom[0]).toMatchObject({
      startValue: Date.UTC(2026, 4, 21),
      endValue: Date.UTC(2026, 10, 21),
    });
    expect(drawn("1Y").dataZoom[1].startValue).toBe(Date.UTC(2025, 10, 21));
    // A series shorter than the period shows all of it.
    expect(drawn("3Y").dataZoom[1].startValue).toBe(Date.UTC(2025, 7, 1));
  });

  it("gives the slider a muted overview line, in the selection too", () => {
    const slider = drawn().dataZoom[1];
    expect(slider.dataBackground.lineStyle).toMatchObject({ width: 1, opacity: 0.6 });
    expect(slider.selectedDataBackground.lineStyle).toEqual(slider.dataBackground.lineStyle);
  });

  it("styles the slider 32px high with the plot's margins and a dashed pointer on hover", () => {
    const option = drawn();
    expect(option.dataZoom[1]).toMatchObject({ type: "slider", height: 32, top: 316 });
    expect(option.tooltip.axisPointer.lineStyle.type).toEqual([3, 3]);
    expect(option.grid).toMatchObject({ left: 72, right: 136, top: 16 });
  });

  it("marks the last values with dots in the series colours and labels the gap with the API's difference and percentage in the gain colour", () => {
    const option = drawn();
    const value = seriesNamed(option, "Portfolio value") as unknown as {
      markPoint: { data: { coord: [number, number]; itemStyle: { color: string } }[] };
      markLine: {
        data: { coord: [number, number] }[][];
        label: { formatter: () => string };
      };
    };
    const lastDay = Date.UTC(2026, 10, 21);
    expect(value.markPoint.data).toEqual([
      { coord: [lastDay, 1250], itemStyle: { color: "#1f6fb2" } },
      { coord: [lastDay, 1000], itemStyle: { color: "#17212b" } },
    ]);
    const [[from, to]] = value.markLine.data;
    expect([from?.coord, to?.coord]).toEqual([
      [lastDay, 1250],
      [lastDay, 1000],
    ]);
    expect(nbsp(value.markLine.label.formatter())).toContain("+€ 250,00");
    expect(value.markLine.label.formatter()).toContain("+25,00%");
  });

  it("shows the API values in a card tooltip with a coloured Difference row", () => {
    const option = drawn();
    const html = nbsp(option.tooltip.formatter([{ dataIndex: 0 }]));
    expect(html).toContain("1 aug 2025");
    expect(html).toContain("Portfolio value");
    expect(html).toContain("€ 800,00");
    expect(html).toContain("Net invested");
    expect(html).toContain("€ 900,00");
    expect(html).toContain("−€ 100,00 (−11,11%)");
    expect(html).toContain("color:#b1361e");
    const gain = nbsp(option.tooltip.formatter({ dataIndex: 2 }));
    expect(gain).toContain("+€ 400,00 (+44,44%)");
    expect(gain).toContain("color:#157a3e");
  });

  it("draws the period's zoom again when the zoom key changes, with the period unchanged", () => {
    setOption.mockClear();
    const { rerender } = render(<PerformanceChart points={points} period="max" zoomKey={0} />);
    expect(setOption).toHaveBeenCalledTimes(1);
    rerender(<PerformanceChart points={points} period="max" zoomKey={1} />);
    expect(setOption).toHaveBeenCalledTimes(2);
  });

  it("leaves the percentage out when the API gives none", () => {
    setOption.mockClear();
    render(
      <PerformanceChart
        period="max"
        points={[point("2026-01-02", "800.00", "0.00", "800.00", null)]}
      />,
    );
    const option = setOption.mock.calls[0][0];
    expect(option.tooltip.formatter({ dataIndex: 0 })).not.toContain("%");
  });

  it("describes the chart for assistive technology and captions the slider", () => {
    render(<PerformanceChart points={points} period="max" />);

    const image = screen.getByRole("img");
    expect(nbsp(image.getAttribute("aria-label") ?? "")).toBe(
      "Line chart of portfolio value and net invested, one point per day from 1 aug 2025 to 21 nov 2026. On 21 nov 2026 portfolio value is 1.250,00 euro and net invested is 1.000,00 euro, a difference of plus 250,00 euro. Use Show as table for every value.",
    );
    expect(screen.getByText("1 aug 2025")).toBeVisible();
    expect(screen.getByText("21 nov 2026")).toBeVisible();
    expect(screen.getByText("Drag the handles or use the period buttons to zoom")).toBeVisible();
    expect(screen.getByText("Value above net invested (gain)")).toBeVisible();
    expect(screen.getByText("Value below net invested (loss)")).toBeVisible();
  });
});

describe("periodStart", () => {
  const ending = (date: string) => [
    point("2020-01-01", "1", "1", "0", null),
    point(date, "1", "1", "0", null),
  ];

  it("keeps a month end in the earlier month, not the day after", () => {
    // 31 August minus six months is the last day of February, not 3 March.
    expect(periodStart(ending("2026-08-31"), "6M")).toBe(Date.UTC(2026, 1, 28));
    expect(periodStart(ending("2024-08-31"), "6M")).toBe(Date.UTC(2024, 1, 29));
    expect(periodStart(ending("2024-02-29"), "1Y")).toBe(Date.UTC(2023, 1, 28));
    expect(periodStart(ending("2026-05-31"), "1Y")).toBe(Date.UTC(2025, 4, 31));
  });

  it("shows the whole series for Max and never starts before the first day", () => {
    expect(periodStart(ending("2026-08-31"), "max")).toBe(Date.UTC(2020, 0, 1));
    expect(
      periodStart(
        [point("2026-07-01", "1", "1", "0", null), point("2026-08-31", "1", "1", "0", null)],
        "3Y",
      ),
    ).toBe(Date.UTC(2026, 6, 1));
  });
});
