import { DateRangeFilter } from "@/components/DateRangeFilter";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { cn } from "@/lib/utils";
import { isFiltered, SOURCE_LABELS, TYPE_LABELS, type TransactionSearch } from "./transactions";
import { useAllSymbols } from "./useAllSymbols";

/** Radix Select needs a non-empty value for "no filter". */
const ALL = "all";

function FilterSelect({
  label,
  allLabel,
  value,
  options,
  onChange,
  className,
}: {
  label: string;
  allLabel: string;
  value: string | undefined;
  options: [string, string][];
  onChange: (value: string | undefined) => void;
  className: string;
}) {
  return (
    <Select value={value ?? ALL} onValueChange={(v) => onChange(v === ALL ? undefined : v)}>
      <SelectTrigger
        aria-label={label}
        className={cn(className, !value && "text-muted-foreground")}
      >
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        <SelectItem value={ALL}>{allLabel}</SelectItem>
        {options.map(([v, text]) => (
          <SelectItem key={v} value={v}>
            {text}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

/** D05 filter band: Symbol, type, source and one date range. Each change goes straight to the URL. */
export function TransactionFilters({
  search,
  onChange,
  onClear,
}: {
  search: TransactionSearch;
  onChange: (patch: TransactionSearch) => void;
  onClear: () => void;
}) {
  const symbols: [string, string][] = useAllSymbols().map((s) => [s.id, s.name]);
  return (
    <div
      role="group"
      aria-label="Filter transactions"
      className="flex flex-wrap items-center gap-2"
    >
      <FilterSelect
        label="Filter by symbol"
        allLabel="All symbols"
        className="w-[260px]"
        value={search.symbol}
        options={symbols}
        onChange={(symbol) => onChange({ symbol })}
      />
      <FilterSelect
        label="Filter by type"
        allLabel="All types"
        className="w-[140px]"
        value={search.type}
        options={Object.entries(TYPE_LABELS)}
        onChange={(type) => onChange({ type: type as TransactionSearch["type"] })}
      />
      <FilterSelect
        label="Filter by source"
        allLabel="All sources"
        className="w-[170px]"
        value={search.source}
        options={Object.entries(SOURCE_LABELS)}
        onChange={(source) => onChange({ source: source as TransactionSearch["source"] })}
      />
      <DateRangeFilter
        className="w-[230px]"
        from={search.from}
        to={search.to}
        onChange={({ from, to }) => onChange({ from, to })}
      />
      {isFiltered(search) && (
        <Button variant="link" className="ml-1 text-[13px]" onClick={onClear}>
          Clear filters
        </Button>
      )}
    </div>
  );
}
