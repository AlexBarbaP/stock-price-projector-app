import { init } from "echarts/core";
import { ETF_THEME, registerEtfTheme } from "./echartsTheme";

/** A real ECharts instance on the theme, rendered to SVG without a DOM size. */
function chartWith(dataZoom: object[]) {
  registerEtfTheme();
  const chart = init(null, ETF_THEME, { renderer: "svg", ssr: true, width: 800, height: 400 });
  chart.setOption({
    xAxis: { type: "category", data: ["a", "b", "c"] },
    yAxis: { type: "value" },
    dataZoom,
    series: [{ type: "line", data: [1, 2, 3] }],
  });
  return chart;
}

type Zoom = Record<string, unknown> & { type: string };

describe("the etfPlanner theme on a real chart", () => {
  beforeAll(() => {
    const root = document.documentElement.style;
    root.setProperty("--chart-zoom", "#a1a1a1");
    root.setProperty("--chart-zoom-fill", "#b2b2b2");
    root.setProperty("--chart-axis", "#c3c3c3");
    root.setProperty("--muted", "#d4d4d4");
    root.setProperty("--card", "#e5e5e5");
  });

  it("gives every zoom slider the design's grey selection, plain handles and no move bar", () => {
    const chart = chartWith([{ type: "inside" }, { type: "slider", height: 36, bottom: 24 }]);
    const zooms = chart.getOption().dataZoom as Zoom[];
    const slider = zooms.find((z) => z.type === "slider");
    expect(slider).toMatchObject({
      height: 36,
      bottom: 24,
      fillerColor: "#b2b2b2",
      borderColor: "#a1a1a1",
      backgroundColor: "#d4d4d4",
      handleStyle: { color: "#e5e5e5", borderColor: "#c3c3c3" },
      moveHandleSize: 0,
      brushSelect: false,
    });
    chart.dispose();
  });
});
