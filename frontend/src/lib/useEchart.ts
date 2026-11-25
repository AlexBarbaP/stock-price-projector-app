import { init, type ECharts } from "echarts/core";
import { useEffect, useRef, type RefObject } from "react";

/**
 * One canvas ECharts instance on `host`: created on mount, resized with the window, disposed on
 * unmount. Callers register their own echarts components and set options on `chart.current`.
 * Shared by the price chart and the performance chart.
 */
export function useEchart(host: RefObject<HTMLDivElement | null>) {
  const chart = useRef<ECharts | null>(null);

  useEffect(() => {
    if (!host.current) return;
    const instance = init(host.current, undefined, { renderer: "canvas" });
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
