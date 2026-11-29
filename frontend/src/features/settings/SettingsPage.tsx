import { Link } from "@tanstack/react-router";
import { PageHeader } from "@/components/PageHeader";
import { cn } from "@/lib/utils";
import { settingsSections } from "./sections";

const DESCRIPTION = "One section per area. Each section saves on its own.";

/**
 * Settings (Settings-*.dc.html): a 12-column grid with the section navigation (span 3) and the
 * selected section's card (span 9). `section` is its id (default: the first).
 */
export function SettingsPage({ section }: { section?: string }) {
  const sections = [...settingsSections].sort((a, b) => a.order - b.order);
  const selected = sections.find((candidate) => candidate.id === section) ?? sections[0];
  if (!selected)
    return (
      <>
        <PageHeader title="Settings" meta={DESCRIPTION} />
        <p className="text-sm text-muted-foreground">No settings yet.</p>
      </>
    );
  const Selected = selected.component;
  return (
    <>
      <PageHeader title="Settings" meta={DESCRIPTION} />
      <div className="grid grid-cols-12 items-start gap-4">
        <nav aria-label="Settings sections" className="col-span-3">
          <ul className="flex flex-col gap-0.5">
            {sections.map(({ id, title }) => {
              const current = id === selected.id;
              return (
                <li key={id}>
                  <Link
                    to="/settings"
                    search={{ section: id }}
                    aria-current={current ? "page" : undefined}
                    className={cn(
                      "block rounded-md px-3 py-1.5 text-sm font-medium text-muted-foreground hover:bg-accent focus-visible:outline-2 focus-visible:outline-ring",
                      current && "bg-accent font-semibold text-foreground",
                    )}
                  >
                    {title}
                  </Link>
                </li>
              );
            })}
          </ul>
        </nav>
        <Selected />
      </div>
    </>
  );
}
