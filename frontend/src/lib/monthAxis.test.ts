import type { ECharts } from "echarts/core";
import { vi } from "vitest";
import { DAY, followMonthZoom, monthAxis, monthStep } from "./monthAxis";

const at = (iso: string) => Date.parse(iso);
const months = (n: number): [number, number] => [0, n * 30.44 * DAY];

type Axis = { axisLabel: { customValues: number[]; formatter: (v: number, i: number) => string } };
const axisOf = (range: [number, number], view: [number, number]) =>
  monthAxis(range, view) as unknown as Axis;

describe("monthStep", () => {
  it.each([
    [1, 1],
    [15, 1],
    [16, 3],
    [30, 3],
    [31, 6],
    [60, 6],
    [61, 12],
    [120, 12],
    [121, 24],
  ])("a view of %i months steps by %i", (length, step) => {
    expect(monthStep(months(length))).toBe(step);
  });
});

describe("monthAxis", () => {
  const range: [number, number] = [at("2026-01-15"), at("2026-06-20")];

  it("ticks every month start inside the range, never mid-month", () => {
    const { customValues } = axisOf(range, range).axisLabel;
    expect(customValues).toEqual([
      at("2026-02-01"),
      at("2026-03-01"),
      at("2026-04-01"),
      at("2026-05-01"),
      at("2026-06-01"),
    ]);
  });

  it("includes a range that starts on the first of a month", () => {
    const { customValues } = axisOf([at("2026-01-01"), at("2026-03-10")], range).axisLabel;
    expect(customValues[0]).toBe(at("2026-01-01"));
  });

  it("keeps only the quarter starts for a view of 16 to 30 months", () => {
    const wide: [number, number] = [at("2024-01-01"), at("2026-03-01")];
    const { customValues } = axisOf(wide, wide).axisLabel;
    expect(customValues.map((t) => new Date(t).getUTCMonth())).toSatisfy((ms: number[]) =>
      ms.every((m) => m % 3 === 0),
    );
    expect(customValues).toContain(at("2025-04-01"));
    expect(customValues).not.toContain(at("2025-05-01"));
  });

  it("ticks only even Januaries for a view of over ten years", () => {
    const long: [number, number] = [at("2010-01-01"), at("2026-01-01")];
    const { customValues } = axisOf(long, long).axisLabel;
    expect(customValues.map((t) => new Date(t).getUTCFullYear())).toEqual([
      2010, 2012, 2014, 2016, 2018, 2020, 2022, 2024, 2026,
    ]);
  });

  it("writes the year on the first label and on January, the bare month name elsewhere", () => {
    const { formatter } = axisOf(range, range).axisLabel;
    expect(formatter(at("2026-02-01"), 0)).toMatch(/2026/);
    expect(formatter(at("2026-03-01"), 1)).not.toMatch(/\d{4}/);
    expect(formatter(at("2027-01-01"), 3)).toMatch(/2027/);
  });

  it("writes the year on every label once the step is over a month", () => {
    const wide: [number, number] = [at("2024-01-01"), at("2026-03-01")];
    const { formatter } = axisOf(wide, wide).axisLabel;
    expect(formatter(at("2025-04-01"), 2)).toMatch(/2025/);
  });
});

describe("followMonthZoom", () => {
  function fakeChart(zoom: () => { startValue?: number; endValue?: number }) {
    const handlers: Record<string, () => void> = {};
    const chart = {
      on: vi.fn((name: string, fn: () => void) => {
        handlers[name] = fn;
      }),
      off: vi.fn(),
      getOption: () => ({ dataZoom: [zoom()] }),
      setOption: vi.fn(),
    };
    return { chart: chart as unknown as ECharts, handlers, setOption: chart.setOption };
  }
  const range: [number, number] = [at("2020-01-01"), at("2026-01-01")];

  it("sets a new axis only when the zoom changes the step", () => {
    let view = { startValue: at("2025-07-01"), endValue: at("2026-01-01") };
    const { chart, handlers, setOption } = fakeChart(() => view);
    followMonthZoom(chart, range);

    handlers.datazoom?.();
    expect(setOption).toHaveBeenCalledTimes(1);
    view = { startValue: at("2025-08-01"), endValue: at("2026-01-01") };
    handlers.datazoom?.();
    expect(setOption).toHaveBeenCalledTimes(1);
    view = { startValue: at("2020-01-01"), endValue: at("2026-01-01") };
    handlers.datazoom?.();
    expect(setOption).toHaveBeenCalledTimes(2);
  });

  it("ignores a zoom event with no window and stops listening when unsubscribed", () => {
    const { chart, handlers, setOption } = fakeChart(() => ({}));
    const stop = followMonthZoom(chart, range);
    handlers.datazoom?.();
    expect(setOption).not.toHaveBeenCalled();
    stop();
    expect(chart.off).toHaveBeenCalledWith("datazoom", handlers.datazoom);
  });
});
