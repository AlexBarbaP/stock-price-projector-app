import { render, screen, within } from "@testing-library/react";
import type { AccuracyResponse, ProjectionResponse } from "@/api/generated";
import { ComparisonTable } from "./ComparisonTable";

const targets = { low: "92.1000", fair: "98.5000", high: "104.8000" };
const accuracy = (over: Partial<AccuracyResponse> = {}): AccuracyResponse => ({
  status: "measured",
  hit_rate: "0.6667",
  median_error: "-0.0280",
  median_abs_error: "0.0415",
  samples: 42,
  reason: null,
  ...over,
});

const model = (id: string, name: string, acc: AccuracyResponse) => ({
  model: id,
  model_name: name,
  score: 47,
  targets,
  touch_probability: null,
  no_value_reason: null,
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
    expect(text(row)).toContain("66,7 %");
    expect(text(row)).toContain("−2,8 %");
    expect(text(row)).toContain("42");
    expect(within(row).getByTitle("Median absolute error: 4,2 %")).toBeVisible();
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
    expect(text(rows[2] as HTMLElement)).toContain("50,0 %");
    expect(screen.getByTitle(/Hit rate: share of past dates/)).toBeVisible();
    expect(screen.getByTitle(/below zero: the fair target was too high/)).toBeVisible();
  });
});
