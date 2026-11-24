import { useQuery } from "@tanstack/react-query";
import type { ComponentProps } from "react";
import { listSymbolsOptions } from "@/api/generated/@tanstack/react-query.gen";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { SOURCE_LABELS, TYPE_LABELS, type TransactionSearch } from "./transactions";

const selectClass =
  "h-9 rounded-md border border-input bg-card px-3 text-sm shadow-xs outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50";

function Labelled({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="flex flex-col gap-1 text-xs font-medium">
      {label}
      {children}
    </label>
  );
}

function Select({
  label,
  options,
  ...props
}: { label: string; options: [string, string][] } & ComponentProps<"select">) {
  return (
    <Labelled label={label}>
      <select className={selectClass} {...props}>
        <option value="">All</option>
        {options.map(([value, text]) => (
          <option key={value} value={value}>
            {text}
          </option>
        ))}
      </select>
    </Labelled>
  );
}

/** D05: Symbol, type, source and a date range. Each change goes straight to the URL. */
export function TransactionFilters({
  search,
  onChange,
  onClear,
}: {
  search: TransactionSearch;
  onChange: (patch: TransactionSearch) => void;
  onClear: () => void;
}) {
  const symbols = useQuery(listSymbolsOptions({ query: { limit: 100 } }));
  const options: [string, string][] = (symbols.data?.items ?? []).map((s) => [s.id, s.name]);
  const filtered = Boolean(
    search.symbol || search.type || search.source || search.from || search.to,
  );
  const empty = (value: string) => value || undefined;
  return (
    <div
      role="group"
      aria-label="Filter transactions"
      className="mb-3 flex flex-wrap items-end gap-3"
    >
      <Select
        label="Symbol"
        options={options}
        value={search.symbol ?? ""}
        onChange={(e) => onChange({ symbol: empty(e.target.value) })}
      />
      <Select
        label="Type"
        options={Object.entries(TYPE_LABELS)}
        value={search.type ?? ""}
        onChange={(e) => onChange({ type: empty(e.target.value) as TransactionSearch["type"] })}
      />
      <Select
        label="Source"
        options={Object.entries(SOURCE_LABELS)}
        value={search.source ?? ""}
        onChange={(e) => onChange({ source: empty(e.target.value) as TransactionSearch["source"] })}
      />
      <Labelled label="From">
        <Input
          type="date"
          value={search.from ?? ""}
          onChange={(e) => onChange({ from: empty(e.target.value) })}
        />
      </Labelled>
      <Labelled label="To">
        <Input
          type="date"
          value={search.to ?? ""}
          onChange={(e) => onChange({ to: empty(e.target.value) })}
        />
      </Labelled>
      {filtered && (
        <Button variant="outline" onClick={onClear}>
          Clear filters
        </Button>
      )}
    </div>
  );
}
