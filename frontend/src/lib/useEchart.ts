import { init, type ECharts } from "echarts/core";
import { ETF_THEME, registerEtfTheme } from "./echartsTheme";
import { useEffect, useRef, type RefObject } from "react";

/**
 * One SVG ECharts instance, on the shared theme, on `host`: created on mount, resized with the window, disposed on
 * unmount. Components and the theme are registered once in `echartsTheme`; callers set options
 * on `chart.current`. Shared by every chart.
 */
export function useEchart(host: RefObject<HTMLDivElement | null>) {
  const chart = useRef<ECharts | null>(null);

  useEffect(() => {
    if (!host.current) return;
    registerEtfTheme();
    const instance = init(host.current, ETF_THEME, { renderer: "svg" });
    chart.current = instance;
    const onResize = () => instance.resize();
    window.addEventListener("resize", onResize);
    return () => {
      window.removeEventListener("resize", onResize);
      instance.dispose();
      chart.current = null;
    };
  }, [host]);

  return chart;
}
