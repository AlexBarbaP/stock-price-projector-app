import { render, screen, within } from "@testing-library/react";
import { Button } from "@/components/ui/button";
import { PageHeader } from "./PageHeader";

describe("PageHeader", () => {
  it("has the page title as the one h1 in the page-title style", () => {
    render(<PageHeader title="Wallet" />);

    expect(screen.getByRole("heading", { level: 1, name: "Wallet" })).toHaveClass(
      "text-page-title",
    );
  });

  it("is at least 64px high with the actions bottom-aligned on the right", () => {
    render(<PageHeader title="Wallet" actions={<Button>Record sale</Button>} />);

    const header = screen.getByRole("banner");
    expect(header).toHaveClass("min-h-header-height", "items-end", "justify-between");
    expect(within(header).getByRole("button", { name: "Record sale" })).toBeVisible();
  });

  it("shows a 13px muted meta line that holds nodes (an ISIN, a badge)", () => {
    render(
      <PageHeader
        title="Vanguard FTSE All-World"
        meta={
          <>
            <span className="font-mono">IE00B3RBWM25</span>
            <span>Euronext Amsterdam · VWRL</span>
          </>
        }
      />,
    );

    const meta = screen.getByText("IE00B3RBWM25").parentElement;
    expect(meta).toHaveClass("text-small", "text-muted-foreground");
    expect(within(meta as HTMLElement).getByText("Euronext Amsterdam · VWRL")).toBeVisible();
  });

  it("shows a breadcrumb above the title, the last crumb as the current page", () => {
    render(
      <PageHeader
        title="Box 3 estimate"
        breadcrumb={[<a href="/wallet">Wallet</a>, "Box 3 estimate"]}
      />,
    );

    const crumbs = screen.getByRole("navigation", { name: "Breadcrumb" });
    expect(within(crumbs).getByRole("link", { name: "Wallet" })).toBeVisible();
    expect(within(crumbs).getByText("Box 3 estimate")).toHaveAttribute("aria-current", "page");
  });

  it("has no breadcrumb or meta line when none is given", () => {
    render(<PageHeader title="Dashboard" />);

    expect(screen.queryByRole("navigation")).toBeNull();
  });

  it("puts an adornment (a status badge) on the title's line, after the h1", () => {
    render(<PageHeader title="Box 3 estimate" titleAdornment={<span>Estimate</span>} />);

    const title = screen.getByRole("heading", { level: 1, name: "Box 3 estimate" });
    expect(title.nextElementSibling).toHaveTextContent("Estimate");
    expect(title.parentElement).toHaveClass("flex", "items-center", "gap-3");
  });
});
