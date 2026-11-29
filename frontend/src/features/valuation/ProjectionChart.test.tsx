import { render, screen } from "@testing-library/react";
import { vi } from "vitest";
import { init, setOption } from "@/test/echartsMock";

vi.mock("echarts/core", async () => (await import("@/test/echartsMock")).echartsCore);
vi.mock("echarts/charts", async () => (await import("@/test/echartsMock")).echartsCharts);
vi.mock("echarts/components", async () => (await import("@/test/echartsMock")).echartsComponents);
vi.mock("echarts/renderers", async () => (await import("@/test/echartsMock")).echartsRenderers);

const { default: ProjectionChart } = await import("./ProjectionChart");

type Model = "trend_channel" | "monte_carlo" | null;
const band = (model: Model) => ({
  model,
  start_date: "2026-11-21",
  end_date: "2027-02-22",
  start_price: "98.3100",
  low: "90.0800",
  fair: "97.7500",
  high: "104.8000",
});
const history = [
  { date: "2023-11-22", close: "80.0000" },
  { date: "2026-11-21", close: "98.3100" },
];

type Series = {
  name: string;
  data: [number, number][];
  areaStyle?: { opacity: number };
  lineStyle?: { width?: number; opacity?: number; type?: unknown };
  endLabel?: { show: boolean; formatter: () => string };
  markLine?: { data: { xAxis: number }[]; label: { formatter: string } };
  markArea?: {
    data: [{ xAxis: number }, { xAxis: number }][];
    label: { formatter: string; position?: unknown; align?: string };
  };
  label?: { formatter: () => string; position?: unknown };
};
const option = () => setOption.mock.calls.at(-1)?.[0] as Record<string, unknown>;
const series = () => option().series as Series[];
const named = (name: string) => series().find((s) => s.name === name);
const plain = (text: string | undefined) => text?.replace(/\u00a0/g, " ");

const MODEL_NAMES = {
  trend_channel: "Log-linear trend channel",
  monte_carlo: "Monte Carlo (GBM)",
  record_high: "Record high / drawdown",
  technical: "Technical indicators",
};

function draw(
  bands = [band(null), band("trend_channel"), band("monte_carlo")],
  periodStart = "2023-11-22",
  modelNames = MODEL_NAMES,
) {
  render(
    <ProjectionChart
      label="Price over the 3Y analysis period"
      history={history}
      bands={bands}
      hidden={["monte_carlo"]}
      windowEnd="2027-02-22"
      periodStart={periodStart}
      targetName="Consensus of 4 models"
      modelNames={modelNames}
      currency="EUR"
    />,
  );
}

describe("ProjectionChart", () => {
  it("draws the price, the target source band and each visible model band as SVG on the shared theme", () => {
    draw();
    expect(init).toHaveBeenCalledWith(expect.anything(), "etfPlanner", { renderer: "svg" });
    expect(screen.getByRole("img", { name: "Price over the 3Y analysis period" })).toBeVisible();
    const names = series().map((s) => s.name);
    expect(names).toContain("Price");
    expect(names).toContain("Consensus of 4 models fair");
    expect(names).toContain("Log-linear trend channel high");
    expect(names.some((n) => n.startsWith("Monte Carlo"))).toBe(false);
  });

  it("names each model band as the API names the model", () => {
    draw(undefined, undefined, { ...MODEL_NAMES, trend_channel: "Trend channel from the API" });
    const names = series().map((s) => s.name);
    expect(names).toContain("Trend channel from the API high");
    expect(names).not.toContain("Log-linear trend channel high");
  });

  it("fans each band out from today's close along the square root of time", () => {
    draw();
    const high = named("Consensus of 4 models high")?.data ?? [];
    expect(high).toHaveLength(21);
    expect(high[0]).toEqual([Date.parse("2026-11-21"), 98.31]);
    expect(high[20]).toEqual([Date.parse("2027-02-22"), 104.8]);
    // A quarter of the way along, the band has opened half of its width: 98.31 + 6.49 × 0.5.
    expect(high[5]?.[1]).toBeCloseTo(101.555, 6);
  });

  it("fills and strokes the target source band strongest and gives each model its own fair dash", () => {
    draw();
    expect(named("Consensus of 4 models range")?.areaStyle?.opacity).toBe(0.2);
    expect(named("Log-linear trend channel range")?.areaStyle?.opacity).toBe(0.08);
    expect(named("Consensus of 4 models high")?.lineStyle).toMatchObject({ width: 2, opacity: 1 });
    expect(named("Log-linear trend channel high")?.lineStyle).toMatchObject({
      width: 1,
      opacity: 0.6,
    });
    expect(named("Consensus of 4 models fair")?.lineStyle).toMatchObject({
      width: 2.5,
      type: [8, 4],
    });
    expect(named("Log-linear trend channel fair")?.lineStyle).toMatchObject({
      width: 2,
      type: [6, 4],
    });
  });

  it("marks today, shades the sell window up to its end date and labels the last close", () => {
    draw();
    const price = named("Price");
    expect(price?.markLine?.data).toEqual([{ xAxis: Date.parse("2026-11-21") }]);
    expect(price?.markLine?.label.formatter).toBe("Today");
    expect(price?.markArea?.data).toEqual([
      [{ xAxis: Date.parse("2026-11-21") }, { xAxis: Date.parse("2027-02-22") }],
    ]);
    expect(price?.markArea?.label.formatter).toBe("22 feb 2027");
    // The window end sits on the row of "Today", above the plot, right-aligned to its date.
    expect(price?.markArea?.label).toMatchObject({ position: ["100%", -5], align: "right" });
    expect(plain(named("Last close")?.label?.formatter())).toBe("€ 98,31");
    // Left of the dot, clear of the Today line and the end of the price line.
    expect(named("Last close")?.label).toMatchObject({ position: "left" });
  });

  it("writes the target source's high, fair and low at the right, with room kept for them", () => {
    draw();
    expect(plain(named("Consensus of 4 models high")?.endLabel?.formatter())).toBe("High € 104,80");
    expect(plain(named("Consensus of 4 models fair")?.endLabel?.formatter())).toBe("Fair € 97,75");
    expect(plain(named("Consensus of 4 models low")?.endLabel?.formatter())).toBe("Low € 90,08");
    expect(named("Log-linear trend channel high")?.endLabel).toBeUndefined();
    expect(option().grid).toMatchObject({ right: 112 });
  });

  it("opens zoomed to three windows before today, and never before the period start", () => {
    draw();
    const zoom = option().dataZoom as { type: string; startValue: number; endValue: number }[];
    expect(zoom.map((z) => z.type)).toEqual(["inside", "slider"]);
    // 93 days to 22 feb 2027, three times over: 279 days before 21 nov 2026.
    expect(zoom[0]).toMatchObject({
      startValue: Date.parse("2026-02-15"),
      endValue: Date.parse("2027-02-22"),
    });
    setOption.mockClear();
    draw(undefined, "2026-05-21");
    const short = option().dataZoom as { startValue: number }[];
    expect(short[1]?.startValue).toBe(Date.parse("2026-05-21"));
  });

  it("writes the slider's span under it: the period start and the window end", () => {
    draw();
    expect(screen.getByText("22 nov 2023")).toBeVisible();
    expect(screen.getByText("22 feb 2027")).toBeVisible();
  });
});
