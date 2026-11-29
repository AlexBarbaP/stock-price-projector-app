import { render, screen, within } from "@testing-library/react";
import { Button } from "./button";
import {
  Table,
  TableBody,
  TableCell,
  TableFooter,
  TableHead,
  TableHeader,
  TableRow,
} from "./table";

function Holdings() {
  return (
    <Table title="Holdings" actions={<Button size="sm">Export</Button>}>
      <TableHeader>
        <TableRow>
          <TableHead>Symbol</TableHead>
          <TableHead align="right">Value</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        <TableRow>
          <TableCell>VWRL</TableCell>
          <TableCell align="right">€ 12.410,37</TableCell>
        </TableRow>
        <TableRow emphasis="current">
          <TableCell>IWDA</TableCell>
          <TableCell align="right">€ 8.000,00</TableCell>
        </TableRow>
      </TableBody>
      <TableFooter>
        <TableRow>
          <TableCell>Total</TableCell>
          <TableCell align="right">€ 20.410,37</TableCell>
        </TableRow>
      </TableFooter>
    </Table>
  );
}

describe("Table", () => {
  it("is a table named by its title bar, with the actions beside the title", () => {
    render(<Holdings />);

    const table = screen.getByRole("table", { name: "Holdings" });
    expect(screen.getByRole("heading", { name: "Holdings" })).toBeVisible();
    expect(screen.getByRole("button", { name: "Export" })).toBeVisible();
    expect(
      within(table)
        .getAllByRole("columnheader")
        .map((h) => h.textContent),
    ).toEqual(["Symbol", "Value"]);
  });

  it("keeps the card title size by default and takes the section size on request", () => {
    const { rerender } = render(<Holdings />);
    expect(screen.getByRole("heading", { name: "Holdings" })).toHaveClass("text-card-title");

    rerender(
      <Table title="Holdings" titleSize="section">
        <TableBody />
      </Table>,
    );
    const heading = screen.getByRole("heading", { name: "Holdings" });
    expect(heading).toHaveClass("text-section-title");
    expect(heading.parentElement).toHaveClass("min-h-[52px]");
  });

  it("styles only a sorted column header, not an unsorted sortable one", () => {
    render(
      <Table title="T">
        <TableHeader>
          <TableRow>
            <TableHead aria-sort="none">A</TableHead>
            <TableHead aria-sort="descending">B</TableHead>
          </TableRow>
        </TableHeader>
      </Table>,
    );
    expect(screen.getByRole("columnheader", { name: "A" })).toHaveClass("text-muted-foreground");
    expect(screen.getByRole("columnheader", { name: "A" }).className).not.toMatch(/aria-\[sort\]/);
    expect(screen.getByRole("columnheader", { name: "B" }).className).toMatch(
      /aria-\[sort=descending\]:text-foreground/,
    );
  });

  it("shows every figure in tabular numerals", () => {
    render(<Holdings />);

    expect(screen.getByRole("table", { name: "Holdings" })).toHaveClass("tnum");
  });

  it("has a muted header row of column headers", () => {
    render(<Holdings />);

    const header = screen.getByRole("columnheader", { name: "Symbol" });
    expect(header).toHaveAttribute("scope", "col");
    expect(header).toHaveClass("bg-muted", "text-muted-foreground");
  });

  it("has compact 40px rows and right-aligns numbers", () => {
    render(<Holdings />);

    const cell = screen.getByRole("cell", { name: "€ 12.410,37" });
    expect(cell).toHaveClass("h-table-row-height", "text-right");
    expect(screen.getByRole("columnheader", { name: "Value" })).toHaveClass("text-right");
  });

  it("has a totals row in the table foot, semibold on the muted fill", () => {
    render(<Holdings />);

    const [, , , totals] = screen.getAllByRole("row");
    expect(totals.parentElement?.tagName).toBe("TFOOT");
    expect(within(totals).getByRole("cell", { name: "€ 20.410,37" })).toBeVisible();
    expect(totals.parentElement).toHaveClass("bg-muted", "font-semibold");
  });

  it("emphasises the current row on the target-source fill", () => {
    render(<Holdings />);

    const current = screen.getByRole("row", { name: /IWDA/ });
    expect(current).toHaveAttribute("data-emphasis", "current");
    expect(current).toHaveClass("bg-target-source-subtle");
  });

  it("takes an aria-label when there is no title bar", () => {
    render(
      <Table aria-label="Months">
        <TableBody>
          <TableRow>
            <TableCell>jan</TableCell>
          </TableRow>
        </TableBody>
      </Table>,
    );

    expect(screen.getByRole("table", { name: "Months" })).toBeVisible();
    expect(screen.queryByRole("heading")).toBeNull();
  });

  it("drops its own frame inside a card when bare", () => {
    const { container } = render(
      <Table bare>
        <TableBody>
          <TableRow>
            <TableCell>VWRL</TableCell>
          </TableRow>
        </TableBody>
      </Table>,
    );

    const frame = container.querySelector("[data-slot=table-container]");
    expect(frame).not.toHaveClass("border");
    expect(frame).not.toHaveClass("rounded-lg");
    expect(screen.getByRole("table")).toHaveClass("[&_tbody_tr:last-child_td]:border-b-0");
  });
});

describe("Table bands", () => {
  it("puts a toolbar band between the title bar and the table, and content below the table, inside the card", () => {
    const { container } = render(
      <Table
        title="Transactions"
        toolbar={<div role="group" aria-label="Filter transactions" />}
        below={<button type="button">Load more</button>}
      >
        <TableHeader>
          <TableRow>
            <TableHead>Date</TableHead>
          </TableRow>
        </TableHeader>
      </Table>,
    );

    const card = container.querySelector('[data-slot="table-container"]') as HTMLElement;
    const filters = within(card).getByRole("group", { name: "Filter transactions" });
    const table = within(card).getByRole("table", { name: "Transactions" });
    const more = within(card).getByRole("button", { name: "Load more" });
    expect(filters.compareDocumentPosition(table) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(table.compareDocumentPosition(more) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("shows an empty state under its title bar instead of the table when `empty` is given", () => {
    render(
      <Table title="Value on 1 jan 2027" titleSize="section" empty={<p>Still ahead</p>}>
        <TableBody />
      </Table>,
    );

    expect(screen.getByRole("heading", { level: 2, name: "Value on 1 jan 2027" })).toBeVisible();
    expect(screen.getByText("Still ahead")).toBeVisible();
    expect(screen.queryByRole("table")).toBeNull();
  });

  it("titles a table inside a titled card with an h3 on request", () => {
    render(
      <Table title="Parsed rows" titleAs="h3">
        <TableBody>
          <TableRow>
            <TableCell>1</TableCell>
          </TableRow>
        </TableBody>
      </Table>,
    );

    expect(screen.getByRole("heading", { level: 3, name: "Parsed rows" })).toBeVisible();
    expect(screen.getByRole("table", { name: "Parsed rows" })).toBeVisible();
  });

  it("tints the title bar and the border in the error tone on request", () => {
    render(
      <Table title="Unreadable rows" titleAs="h3" tone="error">
        <TableBody>
          <TableRow>
            <TableCell>Line 17</TableCell>
          </TableRow>
        </TableBody>
      </Table>,
    );

    const heading = screen.getByRole("heading", { level: 3, name: "Unreadable rows" });
    expect(heading.parentElement).toHaveClass("bg-status-error-subtle", "text-status-error-text");
    expect(heading.closest('[data-slot="table-container"]')).toHaveClass(
      "border-status-error-border",
    );
  });
});
