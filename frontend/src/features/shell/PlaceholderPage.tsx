import { Card, CardContent } from "@/components/ui/card";
import { PageHeader } from "./PageHeader";

/** Shared page of the screens that are not built yet. */
export function PlaceholderPage({ title }: { title: string }) {
  return (
    <>
      <PageHeader title={title} />
      <Card>
        <CardContent>
          <p className="text-sm text-muted-foreground">This screen is coming soon.</p>
        </CardContent>
      </Card>
    </>
  );
}
