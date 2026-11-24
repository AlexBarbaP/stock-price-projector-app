import { Link } from "@tanstack/react-router";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { PageHeader } from "@/features/shell/PageHeader";
import { settingsSections } from "./sections";

/** Section navigation plus the selected section; `section` is its id (default: the first). */
export function SettingsPage({ section }: { section?: string }) {
  const sections = [...settingsSections].sort((a, b) => a.order - b.order);
  const selected = sections.find((candidate) => candidate.id === section) ?? sections[0];
  if (!selected)
    return (
      <>
        <PageHeader title="Settings" />
        <p className="text-sm text-muted-foreground">No settings yet.</p>
      </>
    );
  const Selected = selected.component;
  return (
    <>
      <PageHeader title="Settings" />
      <div className="flex gap-8">
        <nav aria-label="Settings sections" className="w-48 shrink-0">
          <ul className="flex flex-col gap-1">
            {sections.map(({ id, title }) => (
              <li key={id}>
                <Link
                  to="/settings"
                  search={{ section: id }}
                  aria-current={id === selected.id ? "page" : undefined}
                  className={`block rounded-md px-3 py-2 text-sm font-medium outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring ${
                    id === selected.id ? "bg-secondary text-secondary-foreground" : ""
                  }`}
                >
                  {title}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
        <Card className="flex-1">
          <CardHeader>
            <CardTitle>{selected.title}</CardTitle>
          </CardHeader>
          <CardContent>
            <Selected />
          </CardContent>
        </Card>
      </div>
    </>
  );
}
