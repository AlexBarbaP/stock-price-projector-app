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

describe("cn with the design size tokens", () => {
  it.each([
    ["h-table-row-height", "h-12", "h-12"],
    ["h-table-row-height", "h-auto", "h-auto"],
    ["h-control-height", "h-[30px]", "h-[30px]"],
    ["h-control-height-sm", "h-7", "h-7"],
    ["h-header-height", "h-14", "h-14"],
    ["w-sheet-width", "w-[min(1120px,100vw)]", "w-[min(1120px,100vw)]"],
    ["w-sidebar-width", "w-60", "w-60"],
    ["w-auth-panel-width", "w-full", "w-full"],
    ["max-w-dialog-width", "max-w-lg", "max-w-lg"],
    ["max-w-content-max", "max-w-none", "max-w-none"],
    ["min-h-control-height", "min-h-0", "min-h-0"],
  ])("lets a caller's size override %s (%s)", (token, override, expected) => {
    expect(cn(token, override)).toBe(expected);
  });

  it("lets a size token override a raw size", () => {
    expect(cn("h-10", "h-control-height")).toBe("h-control-height");
    expect(cn("w-96", "w-sheet-width")).toBe("w-sheet-width");
  });
});
