import type { ValidationProblem } from "@/api/generated";
import { problemMessages, strayMessages } from "./problem";

const validation = (...locs: (string | number)[][]): ValidationProblem => ({
  type: "about:blank",
  title: "Unprocessable",
  status: 422,
  detail: "invalid",
  instance: "/x",
  errors: locs.map((loc) => ({ loc, msg: `bad ${loc.join(".")}`, type: "value_error" })),
});

describe("problemMessages", () => {
  it("keys a field by the last loc part by default", () => {
    const { fields } = problemMessages(validation(["body", "rate"]));
    expect(fields).toEqual({ rate: "bad body.rate" });
  });

  it("keys by the body path, dropping the body prefix, in path mode", () => {
    const { fields } = problemMessages(
      validation(["body", "thresholds", "lower"], ["body", "period_rule", "steps", 0, "max_days"]),
      "path",
    );
    expect(fields).toEqual({
      "thresholds.lower": "bad body.thresholds.lower",
      "period_rule.steps.0.max_days": "bad body.period_rule.steps.0.max_days",
    });
  });

  it("keeps the first message of a key and turns a plain problem into a form message", () => {
    expect(problemMessages(validation(["body", "a"], ["body", "a"])).fields.a).toBe("bad body.a");
    expect(problemMessages({ detail: "Nope" } as never)).toEqual({
      fields: {},
      form: "Nope",
    });
    expect(problemMessages(null)).toEqual({ fields: {} });
  });
});

describe("strayMessages", () => {
  it("lists messages of fields the form does not show, labelled", () => {
    const fields = { rate: "bad rate", hidden_field: "bad" };
    expect(strayMessages(fields, new Set(["rate"]), (k) => k.replace(/[._]/g, " "))).toEqual([
      "hidden field: bad",
    ]);
  });

  it("shows the bare message for a whole-document problem (empty key)", () => {
    const { fields } = problemMessages(validation(["body"]), "path");
    expect(strayMessages(fields, new Set(), (k) => k)).toEqual(["bad body"]);
  });
});
