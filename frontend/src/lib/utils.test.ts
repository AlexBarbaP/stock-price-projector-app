import { cn } from "./utils";

describe("cn", () => {
  it("keeps a design type-scale size next to a colour (they are different utilities)", () => {
    expect(cn("text-small", "text-muted-foreground")).toBe("text-small text-muted-foreground");
    expect(cn("text-caption text-status-error-text")).toBe("text-caption text-status-error-text");
  });

  it("lets a later type-scale size replace an earlier one", () => {
    expect(cn("text-sm", "text-section-title")).toBe("text-section-title");
    expect(cn("text-kpi", "text-small")).toBe("text-small");
  });
});
