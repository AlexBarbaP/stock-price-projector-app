import { fireEvent, render, screen, within } from "@testing-library/react";
import type { AccuracyResponse, ProjectionResponse } from "@/api/generated";
import { ComparisonTable } from "./ComparisonTable";

const targets = { low: "92.1000", fair: "98.5000", high: "104.8000" };
const accuracy = (over: Partial<AccuracyResponse> = {}): AccuracyResponse => ({
  status: "measured",
  hit_rate: "0.6667",
  median_error: "-0.0280",
  median_abs_error: "0.0415",
  samples: 42,
  min_samples: 20,
  reason: null,
  ...over,
});

const model = (
  id: string,
  name: string,
  acc: AccuracyResponse,
  over: { targets: typeof targets | null; no_value_reason: string | null } = {
    targets,
    no_value_reason: null,
  },
) => ({
  model: id,
  model_name: name,
  score: 47,
  touch_probability: null,
  ...over,
  warnings: [],
  accuracy: acc,
});

function projection(
  models: ReturnType<typeof model>[],
  sourceAccuracy: AccuracyResponse,
): ProjectionResponse {
  return {
    models,
    target_source: {
      default_model: null,
      label: "overpriced",
      score: 47,
      targets,
      notices: [],
      accuracy: sourceAccuracy,
    },
    consensus: { models_used: [], score: 30, targets },
  } as unknown as ProjectionResponse;
}

const text = (el: HTMLElement) => (el.textContent ?? "").replace(/\u00a0/g, " ");

describe("ComparisonTable accuracy columns", () => {
  it("shows hit rate, signed median error with the absolute error in a tooltip, and samples", () => {
    render(
      <ComparisonTable projection={projection([model("a", "Alpha", accuracy())], accuracy())} />,
    );
    const table = screen.getByRole("table", { name: "Model comparison" });
    for (const h of ["Hit rate", "Median error", "Samples"]) {
      expect(within(table).getByText(h)).toBeVisible();
    }
    const row = within(table).getAllByRole("row")[1] as HTMLElement;
    expect(text(row)).toContain("66,7%");
    expect(text(row)).toContain("−2,8%");
    expect(text(row)).toContain("42");
    const tip = within(row).getByRole("button", { name: "−2,8%" });
    fireEvent.focus(tip);
    expect(within(row).getByRole("tooltip")).toHaveTextContent("Median absolute error: 4,2%");
  });

  it("shows n/a with the reason, and Not enough history with the sample count", () => {
    const na = accuracy({
      status: "not_applicable",
      hit_rate: null,
      median_error: null,
      median_abs_error: null,
      samples: null,
      reason: "No targets for windows over 3 months",
    });
    const few = accuracy({
      status: "not_enough_history",
      hit_rate: null,
      median_error: null,
      median_abs_error: null,
      samples: 3,
    });
    render(
      <ComparisonTable
        projection={projection([model("a", "Alpha", na), model("b", "Beta", few)], few)}
      />,
    );
    const rows = within(screen.getByRole("table", { name: "Model comparison" })).getAllByRole(
      "row",
    );
    expect(text(rows[1] as HTMLElement)).toContain("n/a");
    expect(text(rows[1] as HTMLElement)).toContain("No targets for windows over 3 months");
    expect(text(rows[2] as HTMLElement)).toContain("Not enough history (3)");
  });

  it("shows the target-source row accuracy and an info tooltip explaining the columns", () => {
    render(
      <ComparisonTable
        projection={projection([model("a", "Alpha", accuracy())], accuracy({ hit_rate: "0.5000" }))}
      />,
    );
    const rows = within(screen.getByRole("table", { name: "Model comparison" })).getAllByRole(
      "row",
    );
    expect(text(rows[2] as HTMLElement)).toContain("50,0%");
    const info = screen.getByRole("button", { name: "About hit rate and median error" });
    expect(screen.queryByRole("tooltip")).toBeNull();
    fireEvent.focus(info);
    expect(screen.getByRole("tooltip")).toHaveTextContent(/Hit rate: share of past dates/);
    expect(screen.getByRole("tooltip")).toHaveTextContent(
      /below zero: the fair target was too high/,
    );
    fireEvent.blur(info);
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  it("opens and closes the info tooltip by tap or click and closes it on Escape", () => {
    render(
      <ComparisonTable projection={projection([model("a", "Alpha", accuracy())], accuracy())} />,
    );
    const info = screen.getByRole("button", { name: "About hit rate and median error" });
    fireEvent.click(info);
    expect(info).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("tooltip")).toBeVisible();
    fireEvent.keyDown(info, { key: "Escape" });
    expect(screen.queryByRole("tooltip")).toBeNull();
    fireEvent.click(info);
    fireEvent.click(info);
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  it("shows the reason once when the targets cells already give it", () => {
    const reason = "No targets for windows over 3 months";
    const na = accuracy({
      status: "not_applicable",
      hit_rate: null,
      median_error: null,
      median_abs_error: null,
      samples: null,
      reason,
    });
    const p = projection([model("a", "Alpha", na, { targets: null, no_value_reason: reason })], na);
    render(<ComparisonTable projection={p} />);
    const row = within(screen.getByRole("table", { name: "Model comparison" })).getAllByRole(
      "row",
    )[1] as HTMLElement;
    expect(text(row).split(reason)).toHaveLength(2);
    expect(text(row)).toContain("n/a");
  });
});
