import { vi } from "vitest";

/** One ECharts stand-in for the chart tests: jsdom cannot draw, so tests read what reached setOption. */
export const setOption = vi.fn();
export const init = vi.fn(() => ({
  setOption,
  on: vi.fn(),
  off: vi.fn(),
  getOption: vi.fn(),
  resize: vi.fn(),
  dispose: vi.fn(),
}));

export const echartsCore = { init, use: vi.fn(), registerTheme: vi.fn() };
export const echartsCharts = { LineChart: {}, BarChart: {}, CustomChart: {} };
export const echartsComponents = {
  DataZoomComponent: {},
  GridComponent: {},
  LegendComponent: {},
  MarkAreaComponent: {},
  MarkLineComponent: {},
  MarkPointComponent: {},
  TooltipComponent: {},
};
export const echartsRenderers = { SVGRenderer: {} };
