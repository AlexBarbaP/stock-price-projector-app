import { render, screen, within } from "@testing-library/react";
import { Button } from "./button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./card";

describe("Card", () => {
  it("has a title bar with the section title, a help line and an action on the right", () => {
    render(
      <Card aria-labelledby="holdings-title">
        <CardHeader actions={<Button variant="outline">Import CSV</Button>}>
          <CardTitle id="holdings-title">Holdings</CardTitle>
          <CardDescription>Values use the last close.</CardDescription>
        </CardHeader>
        <CardContent>Rows</CardContent>
      </Card>,
    );

    const card = screen.getByRole("region", { name: "Holdings" });
    expect(within(card).getByRole("heading", { level: 2, name: "Holdings" })).toHaveClass(
      "text-section-title",
    );
    expect(within(card).getByText("Values use the last close.")).toHaveClass(
      "text-small",
      "text-muted-foreground",
    );
    expect(within(card).getByRole("button", { name: "Import CSV" })).toBeVisible();
    expect(within(card).getByText("Rows")).toBeVisible();
  });

  it("takes the smaller card title as an h3", () => {
    render(
      <Card>
        <CardHeader>
          <CardTitle as="h3">This month</CardTitle>
        </CardHeader>
      </Card>,
    );

    expect(screen.getByRole("heading", { level: 3, name: "This month" })).toHaveClass(
      "text-card-title",
    );
  });

  it("is a hairline card with the large radius and the small shadow", () => {
    render(<Card data-testid="card" />);

    expect(screen.getByTestId("card")).toHaveClass("rounded-lg", "border", "shadow-sm", "bg-card");
  });

  it("pads the body 20px at the sides and bottom", () => {
    render(<CardContent>Body</CardContent>);

    expect(screen.getByText("Body")).toHaveClass("px-5", "pb-5");
  });
});
