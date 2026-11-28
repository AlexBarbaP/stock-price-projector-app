import { useState } from "react";
import type { PeriodPreset, WindowUnitParam } from "@/api/generated";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { PERIOD_PRESETS, WINDOW_PRESETS, WINDOW_UNITS } from "./labels";
import { parseIntegerInput } from "@/lib/integer";

export type SellWindow = { amount: number; unit: WindowUnitParam };
export type PeriodChoice =
  { kind: "preset"; preset: PeriodPreset } | { kind: "custom"; from: string; to: string };

export type ValuationControlsProps = {
  window: SellWindow;
  onWindow: (window: SellWindow) => void;
  /** The period the API suggests for the window; null while it loads. */
  suggested: PeriodPreset | null;
  /** The owner's own choice; null means the suggested period applies. */
  choice: PeriodChoice | null;
  onChoice: (choice: PeriodChoice) => void;
};

/** D08 controls: sell window (number, unit, presets) and analysis period (presets, custom). */
export function ValuationControls({
  window,
  onWindow,
  suggested,
  choice,
  onChoice,
}: ValuationControlsProps) {
  const [draft, setDraft] = useState(String(window.amount));
  const [customOpen, setCustomOpen] = useState(false);
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");

  const setAmount = (value: string) => {
    setDraft(value);
    const amount = parseIntegerInput(value);
    if (amount !== null && amount >= 1) onWindow({ amount, unit: window.unit });
  };
  const pressed = choice === null ? suggested : choice.kind === "preset" ? choice.preset : null;

  return (
    <section aria-label="Valuation controls" className="flex flex-wrap items-end gap-8">
      <div className="flex flex-col gap-2">
        <label htmlFor="sell-within" className="text-sm font-medium">
          Sell within
        </label>
        <div className="flex items-center gap-2">
          <Input
            id="sell-within"
            type="number"
            min={1}
            step={1}
            className="w-20"
            value={draft}
            onChange={(e) => setAmount(e.target.value)}
          />
          <select
            aria-label="Window unit"
            className="h-9 rounded-md border border-input bg-card px-2 text-sm"
            value={window.unit}
            onChange={(e) =>
              onWindow({ amount: window.amount, unit: e.target.value as WindowUnitParam })
            }
          >
            {WINDOW_UNITS.map((u) => (
              <option key={u.value} value={u.value}>
                {u.label}
              </option>
            ))}
          </select>
          <div role="group" aria-label="Sell window presets" className="flex gap-1">
            {WINDOW_PRESETS.map((p) => (
              <Button
                key={p.label}
                variant="outline"
                aria-pressed={window.amount === p.amount && window.unit === p.unit}
                onClick={() => {
                  setDraft(String(p.amount));
                  onWindow({ amount: p.amount, unit: p.unit });
                }}
              >
                {p.label}
              </Button>
            ))}
          </div>
        </div>
      </div>

      <div className="flex flex-col gap-2">
        <span id="period-label" className="text-sm font-medium">
          Analysis period
        </span>
        <div role="group" aria-labelledby="period-label" className="flex flex-wrap gap-1">
          {PERIOD_PRESETS.map((p) => (
            <Button
              key={p.value}
              variant={pressed === p.value ? "default" : "outline"}
              aria-pressed={pressed === p.value}
              onClick={() => {
                setCustomOpen(false);
                onChoice({ kind: "preset", preset: p.value });
              }}
            >
              {p.label}
            </Button>
          ))}
          <Button
            variant={customOpen || choice?.kind === "custom" ? "default" : "outline"}
            aria-pressed={customOpen || choice?.kind === "custom"}
            onClick={() => setCustomOpen(true)}
          >
            Custom
          </Button>
        </div>
        {suggested && (
          <p className="text-xs text-muted-foreground">
            Suggested for a {window.amount}-{window.unit.slice(0, -1)} window: {suggested}
          </p>
        )}
        {customOpen && (
          <div className="flex items-end gap-2">
            <label className="flex flex-col gap-1 text-xs">
              From
              <Input type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
            </label>
            <label className="flex flex-col gap-1 text-xs">
              To
              <Input type="date" value={to} onChange={(e) => setTo(e.target.value)} />
            </label>
            <Button
              disabled={from === "" || to === ""}
              onClick={() => onChoice({ kind: "custom", from, to })}
            >
              Apply
            </Button>
          </div>
        )}
      </div>
    </section>
  );
}
